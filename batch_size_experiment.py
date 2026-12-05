from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata as metadata
import json
import math
import os
import platform
import random
import time
from pathlib import Path

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
DATASET = "knkarthick/dialogsum"
MODEL_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"
DATASET_REVISION = "a968e7aee0602e257935f1321a02e4287f7d5848"
SEED = 42
TRAIN_N, DEV_N, TEST_N = 256, 64, 64
EPOCHS, SEQ_LEN, MAX_NEW = 2, 320, 96
BATCHES, EFFECTIVE_BATCH, EVAL_BATCH = (1, 2, 4, 8), 8, 4
LR, WD, MAX_GRAD_NORM = 2e-4, 0.01, 1.0
RANK, ALPHA = 8, 16
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj"]
ROUGE_TOL = 2.0  # absolute ROUGE-L F1 points, fixed before training
PPL_TOL = 0.05   # relative PPL tolerance for a separate sensitivity analysis
PROMPT = "Summarize the following dialogue in one or two concise sentences. Give only the summary.\n\nDialogue:\n"
SCHEMA = 1


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def choose_winner(rows):
    ok = [r for r in rows if r.get("status") == "ok"]
    if not ok:
        return None
    best = max(r["validation"]["rougeL"] for r in ok)
    eligible = [r for r in ok if r["validation"]["rougeL"] >= best - ROUGE_TOL - 1e-9]
    winner = min(eligible, key=lambda r: (r["train_seconds"], r["peak_allocated_gib"],
                                        -r["validation"]["rougeL"], r["micro_batch"]))
    min_ppl = min(r["validation"]["perplexity"] for r in ok)
    ppl_eligible = [r for r in ok if r["validation"]["perplexity"] <= min_ppl * (1 + PPL_TOL)]
    ppl_winner = min(ppl_eligible, key=lambda r: (r["train_seconds"], r["peak_allocated_gib"], r["micro_batch"]))
    pareto = []
    for r in ok:
        if not any((s["train_seconds"] <= r["train_seconds"] and
                    s["peak_allocated_gib"] <= r["peak_allocated_gib"] and
                    s["validation"]["rougeL"] >= r["validation"]["rougeL"] and
                    (s["train_seconds"] < r["train_seconds"] or
                     s["peak_allocated_gib"] < r["peak_allocated_gib"] or
                     s["validation"]["rougeL"] > r["validation"]["rougeL"])) for s in ok):
            pareto.append(r["micro_batch"])
    return {"winner_micro_batch": winner["micro_batch"], "best_validation_rougeL": best,
            "rouge_eligible_batches": sorted(r["micro_batch"] for r in eligible),
            "ppl_sensitivity_winner": ppl_winner["micro_batch"], "min_validation_ppl": min_ppl,
            "ppl_eligible_batches": sorted(r["micro_batch"] for r in ppl_eligible),
            "pareto_batches": sorted(pareto), "successful_runs": len(ok)}


def encode_example(row, tokenizer):
    dialogue, summary = row["dialogue"].strip(), row["summary"].strip()
    if not dialogue or not summary:
        return None
    user = {"role": "user", "content": PROMPT + dialogue}
    prompt = tokenizer.apply_chat_template([user], tokenize=True, add_generation_prompt=True)
    # Encode the answer separately: the training prefix is exactly the same
    # token sequence used at inference, including the assistant header.
    response = tokenizer(summary, add_special_tokens=False)["input_ids"]
    if tokenizer.eos_token_id in response:
        raise RuntimeError("Unexpected EOS inside a reference summary.")
    response = response + [tokenizer.eos_token_id]
    if len(response) < 2 or len(response) > MAX_NEW or len(prompt) + len(response) > SEQ_LEN:
        return None
    return {"id": row["id"], "dialogue": dialogue, "reference": summary,
            "prompt": prompt, "response": response, "target_n": len(response)}


def prepare_data(tokenizer, revision):
    from huggingface_hub import hf_hub_download
    splits, stats, seen = {}, {}, set()
    for split, n in [("train", TRAIN_N), ("validation", DEV_N), ("test", TEST_N)]:
        path = hf_hub_download(DATASET, filename=split + ".csv", repo_type="dataset", revision=revision)
        with open(path, encoding="utf-8-sig", newline="") as f:
            raw = list(csv.DictReader(f))
        random.Random(SEED).shuffle(raw)
        picked, scanned, too_long, duplicates = [], 0, 0, 0
        for row in raw:
            scanned += 1
            key = hashlib.sha256(" ".join(row["dialogue"].split()).encode()).hexdigest()
            if key in seen:
                duplicates += 1
                continue
            ex = encode_example(row, tokenizer)
            if ex is None:
                too_long += 1
                continue
            picked.append(ex)
            seen.add(key)
            if len(picked) == n:
                break
        if len(picked) != n:
            raise RuntimeError(f"Not enough eligible examples in {split}: {len(picked)}/{n}")
        digest = hashlib.sha256(json.dumps(picked, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        stats[split] = {"source_rows": len(raw), "selected": len(picked), "scanned": scanned,
                        "excluded_length_or_empty": too_long, "excluded_duplicate_dialogue": duplicates,
                        "ids": [x["id"] for x in picked], "sha256": digest,
                        "input_tokens": sum(len(x["prompt"]) + x["target_n"] for x in picked),
                        "target_tokens_including_eos": sum(x["target_n"] for x in picked),
                        "mean_prompt_tokens": sum(len(x["prompt"]) for x in picked) / n,
                        "mean_target_tokens": sum(x["target_n"] for x in picked) / n}
        splits[split] = picked
    return splits, stats


def groups(items, n):
    for i in range(0, len(items), n):
        yield items[i:i+n]


def batch_tensors(examples, pad):
    import torch
    ids, masks, labels = [], [], []
    for ex in examples:
        p, r = ex["prompt"], ex["response"]
        k = SEQ_LEN - len(p) - len(r)
        ids.append(p + r + [pad] * k)
        masks.append([1] * (len(p) + len(r)) + [0] * k)
        labels.append([-100] * len(p) + r + [-100] * k)
    return tuple(torch.tensor(x, dtype=torch.long, device="cuda") for x in (ids, masks, labels))


def response_loss_sum(model, examples, pad):
    """Exact causal CE on answer tokens only; avoid logits for masked positions.

    For Qwen3ForCausalLM, the transformer produces hidden states h_t and
    lm_head(h_t) predicts token t+1. LoRA modules are inside the transformer.
    This is algebraically the standard shifted, masked causal LM loss.
    """
    import torch
    import torch.nn.functional as F
    ids, mask, labels = batch_tensors(examples, pad)
    base = model.get_base_model()
    hidden = base.model(input_ids=ids, attention_mask=mask, use_cache=False,
                        return_dict=True).last_hidden_state
    targets = labels[:, 1:]
    keep = targets.ne(-100)
    logits = base.lm_head(hidden[:, :-1, :][keep])
    return F.cross_entropy(logits.float(), targets[keep], reduction="sum")


def evaluate_loss(model, examples, pad):
    import torch
    model.eval()
    total, tokens = 0.0, 0
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
        for ex in groups(examples, EVAL_BATCH):
            total += response_loss_sum(model, ex, pad).item()
            tokens += sum(x["target_n"] for x in ex)
    nll = total / tokens
    if not math.isfinite(nll) or nll > 80:
        raise RuntimeError(f"Invalid validation NLL: {nll}")
    return {"nll": nll, "perplexity": math.exp(nll), "target_tokens": tokens, "n": len(examples)}


def evaluate_generation(model, examples, tokenizer):
    import torch
    from rouge_score import rouge_scorer
    from transformers import GenerationConfig
    model.eval()
    scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    scores = {k: 0.0 for k in ("rouge1", "rouge2", "rougeL")}
    predictions = []
    gen_config = GenerationConfig(do_sample=False, num_beams=1, max_new_tokens=MAX_NEW,
                                  eos_token_id=tokenizer.eos_token_id, pad_token_id=tokenizer.pad_token_id,
                                  use_cache=True)
    torch.cuda.synchronize()
    started = time.perf_counter()
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
        for ex in groups(examples, EVAL_BATCH):
            width = max(len(x["prompt"]) for x in ex)
            ids = [([tokenizer.pad_token_id] * (width - len(x["prompt"])) + x["prompt"]) for x in ex]
            masks = [([0] * (width - len(x["prompt"])) + [1] * len(x["prompt"])) for x in ex]
            ids = torch.tensor(ids, dtype=torch.long, device="cuda")
            masks = torch.tensor(masks, dtype=torch.long, device="cuda")
            generated = model.generate(input_ids=ids, attention_mask=masks, generation_config=gen_config)
            tails = generated[:, width:].cpu().tolist()
            for item, tail in zip(ex, tails):
                ended = tokenizer.eos_token_id in tail
                if ended:
                    tail = tail[:tail.index(tokenizer.eos_token_id)]
                pred = tokenizer.decode(tail, skip_special_tokens=True).strip()
                metric = {k: 100.0 * v.fmeasure for k, v in scorer.score(item["reference"], pred).items()}
                for k in scores:
                    scores[k] += metric[k]
                predictions.append({"id": item["id"], "dialogue": item["dialogue"], "reference": item["reference"],
                                    "prediction": pred, "scores": metric,
                                    "generated_tokens": len(tail), "ended_with_eos": ended})
            del ids, masks, generated
    torch.cuda.synchronize()
    n = len(examples)
    result = {k: v / n for k, v in scores.items()}
    result.update(generation_seconds=time.perf_counter() - started,
                  mean_generated_tokens=sum(x["generated_tokens"] for x in predictions) / n,
                  eos_rate=sum(x["ended_with_eos"] for x in predictions) / n,
                  predictions=predictions)
    return result


def evaluate(model, examples, tokenizer):
    result = evaluate_loss(model, examples, tokenizer.pad_token_id)
    result.update(evaluate_generation(model, examples, tokenizer))
    return result


def adapter_state(model):
    return {n: p.detach().cpu().clone() for n, p in model.named_parameters() if p.requires_grad}


def state_digest(state):
    sha = hashlib.sha256()
    for name, tensor in sorted(state.items()):
        sha.update(name.encode())
        sha.update(tensor.float().contiguous().numpy().tobytes())
    return sha.hexdigest()


def restore_adapter(model, state):
    import torch
    params = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if params.keys() != state.keys():
        raise RuntimeError("Adapter parameter names changed.")
    with torch.no_grad():
        for n, p in params.items():
            p.copy_(state[n])
            p.grad = None


def train_one(model, train, dev, tokenizer, b, log):
    import torch
    trainable = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=LR, weight_decay=WD, fused=False, foreach=False)
    scaler = torch.amp.GradScaler("cuda", init_scale=128.0, growth_interval=1000000)
    optimizer.zero_grad(set_to_none=True)
    history, total_steps, total_retries = [], 0, 0
    max_alloc = max_reserved = train_seconds = 0.0
    initial_alloc = torch.cuda.memory_allocated() / 2**30
    for epoch in range(1, EPOCHS + 1):
        model.train()
        order = list(range(len(train)))
        random.Random(SEED + epoch).shuffle(order)
        shuffled = [train[i] for i in order]
        assert len(shuffled) % EFFECTIVE_BATCH == 0
        torch.cuda.empty_cache()
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        started = time.perf_counter()
        epoch_nll, epoch_tokens, retries = 0.0, 0, 0
        for step, effective in enumerate(groups(shuffled, EFFECTIVE_BATCH), 1):
            total_target = sum(x["target_n"] for x in effective)
            # Each optimizer step minimizes the same token-weighted loss for 8
            # examples, independently of how they are split into micro-batches.
            for attempt in range(6):
                optimizer.zero_grad(set_to_none=True)
                nll_sum = torch.zeros((), device="cuda", dtype=torch.float32)
                for micro in groups(effective, b):
                    with torch.autocast("cuda", dtype=torch.float16):
                        loss_sum = response_loss_sum(model, micro, tokenizer.pad_token_id)
                        loss = loss_sum / total_target
                    nll_sum += loss_sum.detach()
                    scaler.scale(loss).backward()
                    del loss, loss_sum
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(trainable, MAX_GRAD_NORM)
                old_scale = scaler.get_scale()
                scaler.step(optimizer)
                scaler.update()
                if scaler.get_scale() >= old_scale:
                    break
                retries += 1
            else:
                raise RuntimeError("Repeated FP16 gradient overflow; unable to make a matched optimizer step.")
            epoch_nll += nll_sum.item()
            epoch_tokens += total_target
            total_steps += 1
            optimizer.zero_grad(set_to_none=True)
            if step % 8 == 0 or step == len(shuffled) // EFFECTIVE_BATCH:
                log(f"  B={b}, epoch {epoch}/{EPOCHS}, update {step}/{len(shuffled)//EFFECTIVE_BATCH}, "
                    f"NLL={epoch_nll/epoch_tokens:.4f}")
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - started
        alloc = torch.cuda.max_memory_allocated() / 2**30
        reserved = torch.cuda.max_memory_reserved() / 2**30
        train_seconds += elapsed
        max_alloc, max_reserved = max(max_alloc, alloc), max(max_reserved, reserved)
        total_retries += retries
        if not math.isfinite(epoch_nll):
            raise RuntimeError("Non-finite training loss.")
        # Validation is outside training time and training memory measurements.
        torch.cuda.empty_cache()
        val = evaluate_loss(model, dev, tokenizer.pad_token_id)
        history.append({"epoch": epoch, "train_nll": epoch_nll / epoch_tokens,
                        "validation_nll": val["nll"], "validation_perplexity": val["perplexity"],
                        "train_seconds": elapsed, "peak_allocated_gib": alloc,
                        "peak_reserved_gib": reserved, "overflow_retries": retries,
                        "optimizer_steps": total_steps, "target_tokens": epoch_tokens})
        log(f"  epoch {epoch}: validation PPL={val['perplexity']:.4f}; time={elapsed:.1f}s; VRAM={alloc:.3f} GiB")
    assert total_steps == EPOCHS * len(train) // EFFECTIVE_BATCH
    del optimizer, scaler
    torch.cuda.empty_cache()
    return {"micro_batch": b, "gradient_accumulation": EFFECTIVE_BATCH // b,
            "status": "ok", "optimizer_steps": total_steps, "overflow_retries": total_retries,
            "train_seconds": train_seconds, "initial_allocated_gib": initial_alloc,
            "peak_allocated_gib": max_alloc, "peak_reserved_gib": max_reserved,
            "examples_per_second": len(train) * EPOCHS / train_seconds,
            "nonpad_tokens_per_second": EPOCHS * sum(len(x["prompt"]) + x["target_n"] for x in train) / train_seconds,
            "padded_tokens_per_second": len(train) * EPOCHS * SEQ_LEN / train_seconds,
            "history": history}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=Path("llm_batch_results.json"))
    parser.add_argument("--resume", action="store_true", help="Continue with the same data, software and GPU model.")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--verbose", dest="quiet", action="store_false", help="Show intermediate progress messages.")
    output.add_argument("--quiet", dest="quiet", action="store_true", help="Suppress intermediate progress messages (default).")
    parser.set_defaults(quiet=True)
    args = parser.parse_args()
    if args.quiet:
        os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    import gc
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, set_seed
    from transformers.utils import logging as hf_logging
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    if args.quiet:
        hf_logging.set_verbosity_error()
        hf_logging.disable_progress_bar()
    else:
        hf_logging.set_verbosity_warning()
    log = (lambda *a: None) if args.quiet else (lambda *a: print(*a, flush=True))
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Select exactly one CUDA GPU in Colab (recommended: T4).")
    if torch.cuda.get_device_capability(0)[0] < 7:
        raise RuntimeError("Use a T4 or a newer NVIDIA GPU.")
    assert TRAIN_N % EFFECTIVE_BATCH == 0 and all(EFFECTIVE_BATCH % b == 0 for b in BATCHES)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    env = {"gpu": torch.cuda.get_device_name(0), "gpu_total_gib": torch.cuda.get_device_properties(0).total_memory / 2**30,
           "compute_capability": list(torch.cuda.get_device_capability(0)), "cuda": torch.version.cuda,
           "python": platform.python_version(), "packages": {p: metadata.version(p) for p in
                    ["torch", "transformers", "peft", "accelerate", "bitsandbytes", "huggingface-hub", "rouge-score"]}}
    old = None
    if args.out.exists():
        if not args.resume:
            raise RuntimeError(f"{args.out} exists. Use --resume or a new --out filename.")
        old = json.loads(args.out.read_text(encoding="utf-8"))
        if old["environment"] != env:
            raise RuntimeError("Environment differs from the saved run. Use a new --out filename.")
    model_rev = MODEL_REVISION
    data_rev = DATASET_REVISION
    protocol = {"schema": SCHEMA, "model": MODEL, "model_revision": model_rev, "dataset": DATASET,
                "dataset_revision": data_rev, "seed": SEED, "train_n": TRAIN_N, "validation_n": DEV_N,
                "test_n": TEST_N, "epochs": EPOCHS, "micro_batches": list(BATCHES), "effective_batch": EFFECTIVE_BATCH,
                "eval_batch": EVAL_BATCH, "seq_len": SEQ_LEN, "max_new_tokens": MAX_NEW, "learning_rate": LR,
                "weight_decay": WD, "max_grad_norm": MAX_GRAD_NORM, "optimizer": "AdamW", "scheduler": "constant",
                "quantization": "NF4 4-bit, double quantization", "compute_dtype": "float16 autocast + GradScaler",
                "lora_rank": RANK, "lora_alpha": ALPHA, "lora_dropout": 0.0, "lora_targets": TARGET_MODULES,
                "gradient_checkpointing": "non-reentrant", "attention": "sdpa", "prompt": PROMPT,
                "loss": "causal cross entropy, answer + EOS tokens only, token-weighted accumulation",
                "data_selection": "seeded shuffled CSV; unique normalized dialogues across splits; no truncation; full prompt+answer <= sequence limit; answer <= max_new_tokens; single reference",
                "train_padding": "right to fixed seq_len; generation left to batch maximum",
                "generation": "greedy, one beam", "rouge": "mean per-example F1 x100, Porter stemming",
                "rouge_tolerance_points": ROUGE_TOL, "ppl_relative_tolerance": PPL_TOL,
                "expected_updates": EPOCHS * TRAIN_N // EFFECTIVE_BATCH,
                "selection": "fastest successful run within 2 ROUGE-L points of best validation score; tie: lower allocated VRAM, higher ROUGE-L, lower B",
                "timing": "training loops only, CUDA synchronized; no model load, validation, generation or adapter saving"}
    if old and old["protocol"] != protocol:
        raise RuntimeError("Protocol differs from the saved run. Use a new --out filename.")
    log(f"GPU: {env['gpu']}; {env['gpu_total_gib']:.2f} GiB. Preparing DialogSum...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=model_rev)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    splits, stats = prepare_data(tokenizer, data_rev)
    if old and old["data"] != stats:
        raise RuntimeError("Selected data differ from the saved run.")
    results = old or {"environment": env, "protocol": protocol, "data": stats, "runs": [], "complete": False}
    write_json(args.out, results)
    if results.get("complete"):
        print(f"Already complete: {args.out.resolve()}")
        return
    log(f"Loading {MODEL} with NF4; the first download may take time...")
    set_seed(SEED)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=torch.float16)
    base = AutoModelForCausalLM.from_pretrained(MODEL, revision=model_rev, quantization_config=quant,
                                               torch_dtype=torch.float16, device_map={"": 0}, attn_implementation="sdpa")
    base.config.use_cache = False
    base = prepare_model_for_kbit_training(base, use_gradient_checkpointing=True,
                                          gradient_checkpointing_kwargs={"use_reentrant": False})
    set_seed(SEED)
    model = get_peft_model(base, LoraConfig(r=RANK, lora_alpha=ALPHA, lora_dropout=0.0, bias="none",
                                          target_modules=TARGET_MODULES, task_type="CAUSAL_LM"))
    del base
    initial = adapter_state(model)
    trainable, total = model.get_nb_trainable_parameters()
    model_info = {"trainable_parameters": trainable, "total_parameters_peft": total,
                  "trainable_percent": 100 * trainable / total, "initial_adapter_sha256": state_digest(initial),
                  "layers": model.config.num_hidden_layers, "hidden_size": model.config.hidden_size}
    if old and "model_info" in old and old["model_info"] != model_info:
        raise RuntimeError("Initial model/adapter parameters differ from the saved run.")
    results["model_info"] = model_info
    ckpt = args.out.with_suffix(".adapters")
    ckpt.mkdir(parents=True, exist_ok=True)
    log(f"Trainable parameters: {trainable:,}/{total:,} ({100*trainable/total:.3f}%).")
    if "zero_shot" not in results:
        log("Evaluating the frozen original model (zero-shot baseline)...")
        with model.disable_adapter():
            zero_val = evaluate(model, splits["validation"], tokenizer)
            zero_test = evaluate(model, splits["test"], tokenizer)
        results["zero_shot"] = {"validation": zero_val, "test": zero_test}
        write_json(args.out, results)
        log(f"Zero-shot: val ROUGE-L={zero_val['rougeL']:.3f}; PPL={zero_val['perplexity']:.3f}")
    done = {r["micro_batch"] for r in results["runs"]}
    for b in BATCHES:
        if b in done:
            log(f"Skipping saved B={b}.")
            continue
        log(f"\n=== micro-batch {b}; gradient accumulation {EFFECTIVE_BATCH//b} ===")
        restore_adapter(model, initial)
        set_seed(SEED)
        gc.collect()
        torch.cuda.empty_cache()
        row = {"micro_batch": b, "gradient_accumulation": EFFECTIVE_BATCH//b}
        try:
            row.update(train_one(model, splits["train"], splits["validation"], tokenizer, b, log))
            row["validation"] = evaluate(model, splits["validation"], tokenizer)
            state = adapter_state(model)
            row["final_adapter_sha256"] = state_digest(state)
            torch.save(state, ckpt / f"b{b}.pt")
            del state
        except torch.cuda.OutOfMemoryError as exc:
            row["status"] = "OOM"
            row["error"] = str(exc)
        finally:
            for p in model.parameters():
                if p.requires_grad:
                    p.grad = None
        gc.collect()
        torch.cuda.empty_cache()
        results["runs"].append(row)
        results["runs"].sort(key=lambda r: r["micro_batch"])
        write_json(args.out, results)
        if row["status"] == "ok":
            log(f"B={b}: {row['train_seconds']:.1f}s, {row['peak_allocated_gib']:.3f} GiB, "
                f"ROUGE-L={row['validation']['rougeL']:.3f}, PPL={row['validation']['perplexity']:.3f}")
        else:
            log(f"B={b}: {row['status']}; moving to the next configuration.")
    selection = choose_winner(results["runs"])
    results["selection"] = selection
    write_json(args.out, results)
    if selection is not None:
        winner = selection["winner_micro_batch"]
        log(f"Selected B={winner} using validation only. Evaluating the selected adapter on test...")
        state = torch.load(ckpt / f"b{winner}.pt", map_location="cpu", weights_only=True)
        selected_row = next(r for r in results["runs"] if r["micro_batch"] == winner)
        if state_digest(state) != selected_row["final_adapter_sha256"]:
            raise RuntimeError("Saved adapter checksum does not match the selected run.")
        restore_adapter(model, state)
        del state
        gc.collect()
        torch.cuda.empty_cache()
        results["selected_test"] = {"micro_batch": winner, **evaluate(model, splits["test"], tokenizer)}
    results["complete"] = len(results["runs"]) == len(BATCHES)
    write_json(args.out, results)
    print(f"\nSaved: {args.out.resolve()}", flush=True)
    print(f"Selected micro-batch: {selection['winner_micro_batch'] if selection else 'none (no successful run)'}", flush=True)


if __name__ == "__main__":
    main()
