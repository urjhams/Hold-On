"""M5 step 1 (KA§6, KB§10): distil model.tar (LoRA adapter) -> merged HF -> GGUF F16 -> Q8_0 (+ Q4_K_M for comparison).
Usage: python ml/merge_convert.py <slm-id> <base-hf-dir> <name>   e.g. ... ~/Downloads/bbh-cache/models/qwen3-0.6b-hf scam-qwen3-0.6b
Outputs in out/<name>/ (gitignored) and models/<name>-Q8_0.gguf (gitignored). Never merge the 1.7B adapter with the 0.6B base."""
import json, subprocess, sys, tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path.home() / "Downloads/bbh-cache"
slm, base, name = sys.argv[1], Path(sys.argv[2]).expanduser(), sys.argv[3]
q8_only = "--q8-only" in sys.argv  # challengers: Q8_0 only
out = ROOT / "out" / name
out.mkdir(parents=True, exist_ok=True)
(ROOT / "models").mkdir(exist_ok=True)


def run(*cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


if not list(out.glob("*.tar")):
    run("distil", "slm", "download", "--destination", out, slm)
tar = next(out.glob("*.tar"))
ext = out / "extracted"
if not ext.exists():
    ext.mkdir()
    with tarfile.open(tar) as t:
        t.extractall(ext, filter="data")
adapter = next(p.parent for p in ext.rglob("adapter_config.json"))
cfg = json.loads((adapter / "adapter_config.json").read_text())
print("adapter:", adapter.relative_to(out), "base in adapter:", cfg.get("base_model_name_or_path"), "r:", cfg.get("r"), "targets:", cfg.get("target_modules"))
if not (("1.7" in name) == ("1.7" in str(base).lower())):
    raise ValueError("base/adapter size mismatch (KB§10)")

merged = out / "merged-hf"
if not (merged / "config.json").exists():
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
    model = AutoModelForCausalLM.from_pretrained(base, torch_dtype=torch.bfloat16)
    model = PeftModel.from_pretrained(model, adapter).merge_and_unload()
    model.save_pretrained(merged, safe_serialization=True)
    AutoTokenizer.from_pretrained(adapter).save_pretrained(merged)  # adapter's tokenizer + chat template
    for f in ("chat_template.jinja",):
        src = next(ext.rglob(f), None)
        if src and not (merged / f).exists():
            (merged / f).write_bytes(src.read_bytes())

f16 = out / f"{name}-F16.gguf"
if not f16.exists():
    run(sys.executable, CACHE / "llama.cpp-src-b12728/convert_hf_to_gguf.py", merged, "--outtype", "f16", "--outfile", f16)
q8 = ROOT / "models" / f"{name}-Q8_0.gguf"
q4 = ROOT / "models" / f"{name}-Q4_K_M.gguf"
quant = CACHE / "llama.cpp-bin-b12728-macos-arm64/llama-quantize"
if not q8.exists():
    run(quant, f16, q8, "Q8_0")
if not q4.exists() and not q8_only:
    run(quant, f16, q4, "Q4_K_M")
mc = next(ext.rglob("model_client.py"), None)
print(json.dumps({"q8": str(q8), "q8_mb": round(q8.stat().st_size / 1e6), "q4": str(q4) if q4.exists() else None, "model_client": str(mc) if mc else None}))
