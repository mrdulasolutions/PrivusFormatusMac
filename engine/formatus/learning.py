import gc
import json
import math
import os
from pathlib import Path
import re
import shutil
import time
from types import SimpleNamespace
from .security import GIB, PACK, Stop, digest, require, verify, write
from . import orders as po


def hashes_code():
    import importlib.metadata as meta
    return {p.name:digest(p) for p in Path(__file__).parent.glob("*.py")} | {
        name:meta.version(name) for name in ("mlx","mlx-lm","transformers")}


def preflight(root):
    import platform
    import psutil
    require(platform.machine() == "arm64" and platform.system() == "Darwin" and
            int(platform.mac_ver()[0].split(".")[0]) >= 27, "This build needs Apple Silicon and macOS 27.")
    import mlx.core as mx
    mem = psutil.virtual_memory()
    require(mem.total >= 16*GIB and mem.available >= 3*GIB, "Close other apps. Allow 3 GiB available on a 16 GiB or larger Mac.")
    require(shutil.disk_usage(root).free >= 5*GIB, "Keep 5 GiB free on your local disk.")
    require(mx.metal.is_available() and mx.default_device() == mx.gpu, "Metal is unavailable.")
    mx.set_memory_limit(3*GIB)
    mx.set_cache_limit(256*1024**2)
    return dict(device=mx.device_info()["device_name"], ram=mem.total, available=mem.available,
                free=shutil.disk_usage(root).free, macOS=platform.mac_ver()[0])


class Session:
    def __init__(self, base, adapter=None, compact=False):
        from mlx_lm import load
        import mlx.core as mx
        mx.random.seed(7)
        from mlx_lm.utils import quantize_model, load_adapters
        self.model, self.tok, config = load(base, return_config=True,
            tokenizer_config={"local_files_only": True, "trust_remote_code": False}, trust_remote_code=False)
        if compact:
            self.model, _ = quantize_model(self.model, config, group_size=64, bits=4)
            mx.eval(self.model.parameters())
        if adapter:
            self.model = load_adapters(self.model, str(adapter))
        self.model.eval()

    def reply(self, text, teach=False):
        from mlx_lm import generate
        chat = [dict(role="user", content=text)] if teach else po.messages(text)
        prompt = self.tok.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
        require(len(self.tok.encode(prompt)) <= 192, "Shorten the request to one order.")
        return generate(self.model, self.tok, prompt=prompt, max_tokens=48, verbose=False).strip()


def unload():
    import mlx.core as mx
    gc.collect()
    mx.clear_cache()


def generate(session, groups, job, folder, second, focus, event, check):
    proposals = folder / "proposals.json"
    cache = json.loads(proposals.read_bytes()) if proposals.exists() else {}
    examples, seen, rejected = [], set(), 0
    for i, o in enumerate(groups["train"]):
        check()
        key = o.part_number
        if key not in cache:
            attempts = []
            for a in ([0, 2, 1] if second else [2, 0, 1]):
                text = session.reply(po.teacher_prompt(o, a), True)
                if po.grounded(text, o):
                    attempts.append(dict(text=text, attempt=a))
                    break
                attempts.append(None)
            cache[key] = attempts
            write(proposals, cache)
        for proposal in cache[key]:
            if not proposal or not po.grounded(proposal["text"], o):
                rejected += 1
                continue
            text = proposal["text"]
            norm = re.sub(r"[^A-Z0-9]", "", text.upper())
            if norm in seen:
                rejected += 1
                continue
            seen.add(norm)
            examples.append(po.example(o, text, o.label(), f"teacher-{proposal['attempt']}", job))
        if i % 8 == 0:
            event(f"Checked {i+1} of {len(groups['train'])} source rows")
    event("Checking example quality")
    accepted = len(examples)
    require(accepted >= max(12, len(groups["train"]) // 2), "Too few grounded teacher examples. Check the CSV or import a reviewed pack.")
    reserved_counts = {o.quantity for group in ("locked","diagnostic","valid") for o in groups[group]}
    used_missing = set()
    for i, o in enumerate(groups["train"]):
        # Deterministic coverage complements accepted teacher proposals.
        if i % 2 == 0:
            text = f"Part {o.part_number} / Qty {o.quantity}"
            examples.append(po.example(o, text, o.label(), "fields", job))
        if i % 5 in (0, 1, 2) or (second and focus == "missing"):
            missing = [f"Please send {o.part_number}.", f"Need {o.quantity} units.",
                       f"Order reference / {o.part_number}", f"Factory PO for {o.quantity} pieces",
                       f"Stock request — part {o.part_number}", f"New order, quantity {o.quantity}",
                       f"Purchase {o.part_number}", f"Line item ({o.quantity} pcs)"]
            text = missing[i % len(missing)]
            if text not in used_missing and (i % 2 == 0 or o.quantity not in reserved_counts):
                examples.append(po.example(o, text, {}, "missing-field", job))
                used_missing.add(text)
            if second and focus == "missing":
                text = f"Backorder {o.part_number} for warehouse" if i % 2 else f"Request {o.quantity} in total."
                if text not in used_missing and (i % 2 or o.quantity not in reserved_counts):
                    examples.append(po.example(o, text, {}, "missing-field-extended", job))
                    used_missing.add(text)
        if second and focus == "fields":
            text = f"Inventory slip: {o.quantity} pcs; code={o.part_number}"
            examples.append(po.example(o, text, o.label(), "alternate-fields", job))
    valid = [po.example(o, text, label, "validation", job) for o, text, label in po.cases(groups["valid"], "valid")]
    require(len(examples) <= 448 and len({x["id"] for x in examples}) == len(examples),
            "Example count or duplication limit reached.")
    for name, data in [("train", examples), ("valid", valid)]:
        write(folder / (name+".jsonl"), "".join(json.dumps(dict(messages=x["messages"]))+"\n" for x in data))
    write(folder / "examples.json", examples)
    return dict(teacher=accepted, rejected=rejected, training=len(examples), validation=len(valid), focus=focus)


def train(session, folder, iters, event, check):
    import mlx.core as mx
    from mlx_lm.lora import CONFIG_DEFAULTS, train_model, load_dataset
    import numpy as np
    np.random.seed(7)
    adapter = folder / "adapter"
    args = SimpleNamespace(**(CONFIG_DEFAULTS | dict(train=True, model=PACK["revision"], data=str(folder),
        adapter_path=str(adapter), batch_size=4, iters=iters, num_layers=12, learning_rate=.00003,
        mask_prompt=True, seed=7, steps_per_report=5, steps_per_eval=30, val_batches=4,
        max_seq_length=192, save_every=iters)))
    train_set, val_set, _ = load_dataset(args, session.tok)
    metrics = []

    class Observer:
        def record(self, info):
            check()
            row = {key: float(value) for key, value in info.items()}
            require(all(math.isfinite(v) for v in row.values()), "Training diverged. No version was qualified.")
            metrics.append(row)
            if "train_loss" in row:
                event(f"Step {int(row['iteration'])} of {iters} · Loss {row['train_loss']:.4f}")
        on_train_loss_report = record
        on_val_loss_report = record

    start = time.monotonic()
    train_model(args, session.model, train_set, val_set, Observer())
    elapsed = time.monotonic()-start
    weights = mx.load(str(adapter/"adapters.safetensors"))
    require(any(k.endswith("lora_b") and mx.any(w != 0).item() for k, w in weights.items())
            and all(mx.all(mx.isfinite(w)).item() for w in weights.values()), "Invalid adapter weights.")
    config = adapter / "adapter_config.json"
    write(config, json.loads(config.read_bytes()) | dict(data=".", adapter_path="."))
    write(folder/"metrics.json", metrics)
    return dict(seconds=round(elapsed, 3), last=metrics[-1], peak=mx.get_peak_memory())


def hashes(folder):
    return {str(p.relative_to(folder)): digest(p) for p in sorted(folder.rglob("*")) if p.is_file()}


def sealed(folder, expected):
    require(not folder.is_symlink() and all(not p.is_symlink() for p in folder.rglob("*"))
            and hashes(folder) == expected, "Artifact integrity failed. Start a new version.")


def run(root, folder, groups, job, event, check, checkpoint, rounds=2, iters=90, compact=False):
    import mlx.core as mx
    started = time.monotonic()
    hardware = preflight(root)
    base = verify(root / "base")
    def student(adapter=None):
        return Session(base, adapter, compact)
    locked, diag = (po.cases(groups[k], k) for k in ["locked", "diagnostic"])
    def test(model, tasks):
        begin = time.monotonic()
        def predict(text):
            check()
            return model.reply(text)
        return po.evaluate(tasks, predict) | dict(seconds=round(time.monotonic()-begin, 3))

    def cached(name, work, files=None):
        check()
        receipt = folder / (name+".json")
        if checkpoint(name, receipt, False):
            data = json.loads(receipt.read_bytes())
            if files:
                sealed(files, data["files"])
            return data
        data = work()
        if files:
            data["files"] = hashes(files)
        write(receipt, data)
        checkpoint(name, receipt, True)
        return data

    event("Testing the original model")
    transfer = po.transfer_suite(groups)
    baseline = cached("baseline", lambda: test(student(), locked))
    unload()
    reference = cached("reference", lambda: test(student(), transfer))
    unload()
    history = []
    focus = "initial"
    for i in range(rounds):
        target = folder / f"round{i+1}"
        data = target / "data"
        data.mkdir(exist_ok=True, parents=True)
        event("Creating training examples" if not i else f"Improving specific weaknesses · {focus}")
        stats = cached(f"dataset{i}", lambda: generate(Session(base), groups, job, data, i, focus, event, check), data)
        unload()
        event(f"Validated {stats['training']} examples · {stats['teacher']} from teacher · {stats['rejected']} rejected")
        def fit():
            event("Teaching your model")
            return train(student(), target, iters, event, check)
        adapter = target / "adapter"
        # Trainer reads only clean, local files.
        for name in ("train.jsonl", "valid.jsonl"):
            shutil.copyfile(data / name, target / name)
        metrics = cached(f"fit{i}", fit, adapter)
        unload()
        event("Checking diagnostic orders")
        score = cached(f"diagnostic{i}", lambda: test(student(adapter), diag))
        unload()
        history.append(dict(round=i+1, dataset=stats, training=metrics, diagnostic=score))
        if score["passed"] == score["total"]:
            break
        focus = "missing" if score["abstained"] < 2 else "fields"
    best = max(history, key=lambda row: (row["diagnostic"]["passed"], row["diagnostic"]["abstained"]))
    event("Testing what it learned")
    adapter = folder / f"round{best['round']}" / "adapter"
    candidate = cached("candidate", lambda: test(student(adapter), locked))
    unload()
    wider = cached("transfer", lambda: test(student(adapter), transfer))
    check()
    return dict(quantization="affine-4-group64" if compact else "none", baseline=baseline, candidate=candidate, history=history, selected=best["round"],
                transfer=dict(suite="synthetic-transfer-v1", base=reference, candidate=wider),
                qualified=po.qualifies(baseline, candidate) and po.qualifies(reference, wider), hardware=hardware, peak=mx.get_peak_memory(),
                seconds=round(time.monotonic()-started, 3), system=po.SYSTEM, pack=PACK)
