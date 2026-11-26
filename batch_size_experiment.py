import csv
import gc
import json
import time
from pathlib import Path

import numpy as np
import torch
import transformers
import datasets
from datasets import load_dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
    set_seed,
)

MODEL_ID = "distilbert/distilbert-base-uncased"
DATASET_ID = "nyu-mll/glue"
SEED = 42
TRAIN_N = 4000
MAX_LENGTH = 128
BATCH_SIZES = (1, 2, 4, 8)
RESULT_COLUMNS = (
    "batch_size", "status", "val_accuracy", "val_loss", "peak_vram_alloc_gib",
    "peak_vram_reserved_gib", "training_seconds", "samples_per_second", "optimizer_steps",
)


def tokenize_data(split, tokenizer):
    def encode(examples):
        return tokenizer(
            examples["sentence"], truncation=True,
            padding="max_length", max_length=MAX_LENGTH,
        )

    return split.map(encode, batched=True, remove_columns=["sentence", "idx"]).rename_column(
        "label", "labels"
    )


def compute_metrics(prediction):
    predictions = np.argmax(prediction.predictions, axis=-1)
    return {"accuracy": float(np.mean(predictions == prediction.label_ids))}


def run():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required to measure VRAM; no runs were executed.")
    if torch.cuda.device_count() != 1:
        raise RuntimeError("Use exactly one visible GPU, for example CUDA_VISIBLE_DEVICES=0.")

    environment = {
        "gpu": torch.cuda.get_device_name(0),
        "pytorch": torch.__version__,
        "transformers": transformers.__version__,
        "datasets": datasets.__version__,
        "model": MODEL_ID,
        "dataset": DATASET_ID + "/sst2",
        "train_examples": TRAIN_N,
        "validation_examples": 872,
        "seed": SEED,
        "max_length": MAX_LENGTH,
        "num_train_epochs": 3,
        "learning_rate": 2e-5,
        "lr_scheduler_type": "constant",
        "eval_batch_size": 8,
    }
    Path("batch_size_environment.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    raw = load_dataset(DATASET_ID, "sst2")
    train_raw = raw["train"].shuffle(seed=SEED).select(range(TRAIN_N))
    validation_raw = raw["validation"]
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    train_ds = tokenize_data(train_raw, tokenizer)
    validation_ds = tokenize_data(validation_raw, tokenizer)

    rows = []
    for batch_size in BATCH_SIZES:
        set_seed(SEED)  # identical randomly initialized classification head
        model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID, num_labels=2)
        args = TrainingArguments(
            output_dir=f"batch_runs/b{batch_size}",
            per_device_train_batch_size=batch_size,
            per_device_eval_batch_size=8,
            num_train_epochs=3,
            max_steps=-1,
            learning_rate=2e-5,
            lr_scheduler_type="constant",
            warmup_steps=0,
            weight_decay=0.01,
            optim="adamw_torch",
            gradient_accumulation_steps=1,
            eval_strategy="epoch",
            save_strategy="no",
            logging_strategy="no",
            report_to="none",
            seed=SEED,
            data_seed=SEED,
            fp16=False,
            bf16=False,
            auto_find_batch_size=False,
            dataloader_num_workers=0,
            disable_tqdm=True,
        )
        trainer = Trainer(
            model=model,
            args=args,
            train_dataset=train_ds,
            eval_dataset=validation_ds,
            processing_class=tokenizer,
            compute_metrics=compute_metrics,
        )
        row = {name: "" for name in RESULT_COLUMNS}
        row["batch_size"] = batch_size
        try:
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            output = trainer.train()  # includes validation at the end of each epoch
            torch.cuda.synchronize()
            seconds = time.perf_counter() - start
            peak_alloc = torch.cuda.max_memory_allocated() / (1024**3)
            peak_reserved = torch.cuda.max_memory_reserved() / (1024**3)
            validation = trainer.evaluate()  # outside measured training time
            row.update(
                status="ok",
                val_accuracy=round(validation["eval_accuracy"], 6),
                val_loss=round(validation["eval_loss"], 6),
                peak_vram_alloc_gib=round(peak_alloc, 3),
                peak_vram_reserved_gib=round(peak_reserved, 3),
                training_seconds=round(seconds, 2),
                samples_per_second=round(TRAIN_N * 3 / seconds, 2),
                optimizer_steps=output.global_step,
            )
        except torch.cuda.OutOfMemoryError:
            row["status"] = "OOM"
        finally:
            rows.append(row)
            del trainer, model
            gc.collect()
            torch.cuda.empty_cache()
        print(row)

    with Path("batch_size_results.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print("Saved: batch_size_results.csv and batch_size_environment.json")


if __name__ == "__main__":
    run()
