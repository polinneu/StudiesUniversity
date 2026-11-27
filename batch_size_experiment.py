from __future__ import annotations

import argparse
import csv
import gc
import json
import math
import time
from pathlib import Path

MODEL = "distilbert/distilbert-base-uncased"
DATASET = "nyu-mll/glue"
SEED, TRAIN_N, EPOCHS, MAX_LENGTH, EVAL_B = 42, 4000, 3, 128, 8
LR, WEIGHT_DECAY, ACC_TOL = 2e-5, 0.01, 0.01
BATCHES = (1, 2, 4, 8)
COLUMNS = ("batch_size", "status", "val_accuracy", "val_loss",
           "peak_vram_alloc_gib", "peak_vram_reserved_gib", "training_seconds",
           "samples_per_second", "optimizer_steps")


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def run_experiment(out, allow_other_gpu=False):
    import numpy as np
    import torch
    import transformers
    import datasets
    import accelerate
    from datasets import load_dataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, Trainer, TrainingArguments, set_seed

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Use one CUDA GPU (Colab: T4 GPU), not CPU or multiple GPUs.")
    gpu = torch.cuda.get_device_name(0)
    if "T4" not in gpu and not allow_other_gpu:
        raise RuntimeError(f"Expected NVIDIA T4, detected {gpu}. Use --allow-other-gpu only if intentional.")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    env = {
        "gpu": gpu, "gpu_total_gib": torch.cuda.get_device_properties(0).total_memory / 1024**3,
        "torch": torch.__version__, "transformers": transformers.__version__,
        "datasets": datasets.__version__, "accelerate": accelerate.__version__,
        "cuda": torch.version.cuda, "model": MODEL, "dataset": DATASET + "/sst2",
        "train_n": TRAIN_N, "validation_n": 872, "seed": SEED, "epochs": EPOCHS,
        "max_length": MAX_LENGTH, "learning_rate": LR, "weight_decay": WEIGHT_DECAY,
        "scheduler": "constant", "precision": "FP32", "eval_batch_size": EVAL_B,
        "gradient_accumulation_steps": 1, "accuracy_tolerance": ACC_TOL,
    }
    write_json(out / "batch_size_environment.json", env)
    raw = load_dataset(DATASET, "sst2")
    train_raw = raw["train"].shuffle(seed=SEED).select(range(TRAIN_N))
    val_raw = raw["validation"]
    assert len(val_raw) == env["validation_n"], "Unexpected validation split size."
    tokenizer = AutoTokenizer.from_pretrained(MODEL)

    def encode(examples):
        return tokenizer(examples["sentence"], truncation=True, padding="max_length", max_length=MAX_LENGTH)

    def prepare(split):
        return split.map(encode, batched=True, remove_columns=[c for c in split.column_names if c != "label"]).rename_column("label", "labels")

    train_ds, val_ds = prepare(train_raw), prepare(val_raw)
    env["train_fingerprint"] = train_ds._fingerprint
    env["validation_fingerprint"] = val_ds._fingerprint
    write_json(out / "batch_size_environment.json", env)

    def compute_metrics(p):
        logits = p.predictions[0] if isinstance(p.predictions, tuple) else p.predictions
        return {"accuracy": float(np.mean(np.argmax(logits, axis=-1) == p.label_ids))}

    def run_one(b):
        model = trainer = None
        row = dict.fromkeys(COLUMNS, "")
        row["batch_size"] = b
        history = []
        try:
            gc.collect()
            torch.cuda.empty_cache()
            set_seed(SEED)
            model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=2)
            args = TrainingArguments(
                output_dir=str(out / "runs" / f"b{b}"),
                per_device_train_batch_size=b, per_device_eval_batch_size=EVAL_B,
                num_train_epochs=EPOCHS, max_steps=-1, learning_rate=LR,
                lr_scheduler_type="constant", warmup_steps=0, weight_decay=WEIGHT_DECAY,
                optim="adamw_torch", gradient_accumulation_steps=1,
                eval_strategy="epoch", logging_strategy="epoch", save_strategy="no",
                report_to="none", seed=SEED, data_seed=SEED, fp16=False, bf16=False,
                tf32=False, auto_find_batch_size=False, dataloader_num_workers=0,
                dataloader_drop_last=False, skip_memory_metrics=True,
                load_best_model_at_end=False, disable_tqdm=False,
            )
            trainer = Trainer(model=model, args=args, train_dataset=train_ds,
                              eval_dataset=val_ds, processing_class=tokenizer,
                              compute_metrics=compute_metrics)
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            train_output = trainer.train()
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - start
            alloc = torch.cuda.max_memory_allocated() / 1024**3
            reserved = torch.cuda.max_memory_reserved() / 1024**3
            history = [dict(x) for x in trainer.state.log_history]
            vals = [x for x in history if "eval_accuracy" in x and "eval_loss" in x]
            assert len(vals) == EPOCHS, "Expected one validation after each epoch."
            final = vals[-1]  # last epoch, no additional evaluation outside timed train()
            assert train_output.global_step == math.ceil(TRAIN_N / b) * EPOCHS
            row.update(status="ok", val_accuracy=float(final["eval_accuracy"]),
                       val_loss=float(final["eval_loss"]), peak_vram_alloc_gib=alloc,
                       peak_vram_reserved_gib=reserved, training_seconds=elapsed,
                       samples_per_second=TRAIN_N * EPOCHS / elapsed,
                       optimizer_steps=int(train_output.global_step))
            if not all(math.isfinite(row[k]) for k in COLUMNS[2:]):
                raise RuntimeError(f"Non-finite metrics in batch {b}.")
        except torch.cuda.OutOfMemoryError:
            row["status"] = "OOM"
            if trainer is not None:
                history = [dict(x) for x in trainer.state.log_history]
        finally:
            del trainer, model
        # Outside exception scope: release references held by the OOM traceback.
        gc.collect()
        torch.cuda.empty_cache()
        return row, history

    rows, histories = [], {}
    for b in BATCHES:
        print(f"\n=== BATCH SIZE {b} ===", flush=True)
        row, history = run_one(b)
        rows.append(row)
        histories[str(b)] = history
        # Save after every completed configuration, even if a later run fails.
        write_csv(out / "batch_size_results.csv", rows)
        write_json(out / "batch_size_history.json", histories)
        print(row, flush=True)
    return rows, env, histories


def select_winner(rows):
    ok = [r for r in rows if r["status"] == "ok"]
    if not ok:
        return None, None, []
    best_acc = max(r["val_accuracy"] for r in ok)
    eligible = [r for r in ok if r["val_accuracy"] >= best_acc - ACC_TOL - 1e-12]
    winner = min(eligible, key=lambda r: (r["training_seconds"], r["peak_vram_reserved_gib"],
                                          -r["val_accuracy"], r["batch_size"]))
    return winner, best_acc, eligible


def hypothesis_result(rows):
    by_b = {r["batch_size"]: r for r in rows}
    a, b = by_b[1], by_b[8]
    if a["status"] != "ok" or b["status"] != "ok":
        return False, "условие успешного завершения обоих крайних вариантов не выполнено (OOM)"
    checks = [b["training_seconds"] < a["training_seconds"],
              b["peak_vram_alloc_gib"] > a["peak_vram_alloc_gib"],
              b["val_accuracy"] >= a["val_accuracy"] - ACC_TOL - 1e-12]
    labels = ["уменьшение времени", "рост выделенной VRAM", "accuracy не ниже baseline более чем на 1 п.п."]
    details = "; ".join(label + (" --- да" if yes else " --- нет") for label, yes in zip(labels, checks))
    return all(checks), details


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=Path("batch_size_output"))
    parser.add_argument("--allow-other-gpu", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows, _, _ = run_experiment(args.out, args.allow_other_gpu)

    winner, _, _ = select_winner(rows)
    confirmed, details = hypothesis_result(rows)
    print("\nWINNER:", winner["batch_size"] if winner else "none (all OOM)")
    print("HYPOTHESIS:", "confirmed in this run" if confirmed else "not confirmed in this run")
    print(details)
    print(f"Experiment results saved to: {args.out.resolve()}")


if __name__ == "__main__":
    main()
