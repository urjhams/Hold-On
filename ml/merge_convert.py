"""M5 step 1 (KA§6, KB§10): distil model.tar (LoRA adapter) -> merged HF -> GGUF F16 -> Q8_0 (+ Q4_K_M for comparison).
Usage: python ml/merge_convert.py <slm-id> <base-hf-dir> <name>   e.g. ... ~/Downloads/bbh-cache/models/qwen3-0.6b-hf scam-qwen3-0.6b
Outputs in out/<name>/ (gitignored) and models/<name>-Q8_0.gguf (gitignored). Never merge the 1.7B adapter with the 0.6B base.

Supply chain (Aikido): every external artifact is checked against ml/artifacts.sha256 before use (base model before
merging, llama.cpp converter before conversion, llama-quantize before quantizing); a mismatch is refused. The
downloaded model.tar is treated as untrusted: its SHA-256 goes to out/<name>/provenance.json (and must match on
later runs), and it is extracted member by member under count / size limits (regular files and dirs only).
Self-test: python ml/merge_convert.py --self-test"""
import hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile, time
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path.home() / "Downloads/bbh-cache"
PINS_FILE = ROOT / "ml" / "artifacts.sha256"
CONVERTER = ("llama.cpp-src-b12728/convert_hf_to_gguf.py", "llama.cpp-src-b12728/conversion/", "llama.cpp-src-b12728/gguf-py/")
QUANTIZER = ("llama.cpp-bin-b12728-macos-arm64/",)
# model.tar limits: today's adapters are 12 members, <= 63 MB in total.
MAX_TAR_BYTES = 1 << 30      # 1 GiB on disk
MAX_MEMBERS = 256
MAX_MEMBER_BYTES = 512 << 20  # 512 MiB per file
MAX_TOTAL_BYTES = 1 << 30     # 1 GiB expanded
# Adapter archive: weights only as safetensors; pickle-capable formats are refused before anything is loaded (Aikido).
PICKLE_SUFFIXES = {".bin", ".pt", ".pth", ".pkl", ".pickle", ".ckpt", ".npy", ".npz", ".joblib"}
# files a from_pretrained() of the base dir could load: all must be pinned
LOADABLE = {".safetensors", ".bin", ".pt", ".pth", ".json", ".py", ".txt", ".jinja", ".model", ".gguf"}


class Refused(SystemExit):
    def __init__(self, msg):
        super().__init__("refused: " + msg)


def run(*cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_pins(path=PINS_FILE):
    pins = {}
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        digest, rel = line.split(None, 1)
        pins[rel.strip()] = digest.lower()
    return pins


def verify(pins, prefixes, root=CACHE):
    """Check every pinned file under the prefixes (paths relative to root). Returns {rel: sha256}."""
    entries = {r: d for r, d in pins.items() if r.startswith(tuple(prefixes))}
    if not entries:
        raise Refused(f"no SHA-256 pins for {prefixes} in {PINS_FILE.name}")
    for rel, want in sorted(entries.items()):
        p = root / rel
        if not p.is_file():
            raise Refused(f"pinned file missing: {rel}")
        if sha256(p) != want:
            raise Refused(f"SHA-256 mismatch: {rel}")
    print(f"verified {len(entries)} pinned files under {', '.join(prefixes)}", flush=True)
    return entries


def private_dir(tag):
    """A fresh 0700 directory owned by us: staged copies live here, out of reach of other users and processes."""
    base = ROOT / "out" / ".stage"
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=tag + "-", dir=base))


def clone(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if subprocess.run(["cp", "-c", "-p", str(src), str(dst)], capture_output=True).returncode != 0:  # APFS clone, else copy
        shutil.copy2(src, dst)


def stage(pins, prefixes, root=CACHE, tag="stage"):
    """Copy every pinned file under the prefixes into a private dir, THEN hash the copies; later steps use only the
    copies, so the verified bytes are the bytes used (Aikido: no check-then-use race on the shared cache).
    Returns (stage_root, {rel: sha256}); stage_root mirrors root's layout."""
    entries = {r: d for r, d in pins.items() if r.startswith(tuple(prefixes))}
    if not entries:
        raise Refused(f"no SHA-256 pins for {prefixes} in {PINS_FILE.name}")
    dst_root = private_dir(tag)
    for rel, want in sorted(entries.items()):
        src = root / rel
        if not src.is_file():
            raise Refused(f"pinned file missing: {rel}")
        dst = dst_root / rel
        clone(src, dst)
        if sha256(dst) != want:
            raise Refused(f"SHA-256 mismatch: {rel}")
    print(f"staged and verified {len(entries)} pinned files under {', '.join(prefixes)}", flush=True)
    return dst_root, entries


def check_adapter_files(adapter_root):
    """Only safetensors weights may load: refuse pickle-capable files and require adapter_model.safetensors."""
    bad = sorted(str(p.relative_to(adapter_root)) for p in adapter_root.rglob("*") if p.is_file() and p.suffix.lower() in PICKLE_SUFFIXES)
    if bad:
        raise Refused(f"pickle-capable files in the model archive: {bad}")
    if not any(adapter_root.rglob("adapter_model.safetensors")):
        raise Refused("model archive has no adapter_model.safetensors")


def select_adapter(adapter_root):
    """The directory handed to PEFT must itself hold adapter_model.safetensors and no pickle-capable weights, so
    the legacy adapter_model.bin loader can never be reached, whatever else the archive contains."""
    for cfg in sorted(adapter_root.rglob("adapter_config.json")):
        d = cfg.parent
        if not (d / "adapter_model.safetensors").is_file():
            raise Refused(f"adapter dir {d.relative_to(adapter_root)} has no adapter_model.safetensors")
        if any(p.is_file() and p.suffix.lower() in PICKLE_SUFFIXES for p in d.iterdir()):
            raise Refused(f"pickle-capable files in adapter dir {d.relative_to(adapter_root)}")
        return d
    raise Refused("model archive has no adapter_config.json")


def unpinned(pins, rel_dir, suffixes, root=CACHE, recursive=False):
    """Files in root/rel_dir with a loadable suffix that ml/artifacts.sha256 does not pin."""
    d = root / rel_dir
    it = d.rglob("*") if recursive else d.iterdir()
    return sorted(str(p.relative_to(root)) for p in it
                  if p.is_file() and p.suffix in suffixes and "__pycache__" not in p.parts and str(p.relative_to(root)) not in pins)


def base_prefix(base, root=CACHE):
    try:
        rel = base.resolve().relative_to(root.resolve())
    except ValueError:
        raise Refused(f"base model must be a pinned dir inside the bbh-cache, got {base.name}")
    return rel.as_posix().rstrip("/") + "/"


def safe_extract(tar_path, dest, refuse_suffixes=()):
    """Preflight then extract an untrusted tar: regular files and dirs only, relative paths, count/size budgets;
    members whose suffix is in refuse_suffixes are refused before anything is written to disk."""
    if tar_path.stat().st_size > MAX_TAR_BYTES:
        raise Refused(f"{tar_path.name} larger than {MAX_TAR_BYTES} bytes")
    members, total = [], 0
    with tarfile.open(tar_path) as t:
        for m in t:  # incremental: never materialise an unbounded member list
            if len(members) >= MAX_MEMBERS:
                raise Refused(f"{tar_path.name} has more than {MAX_MEMBERS} members")
            name = PurePosixPath(m.name)
            if name.is_absolute() or ".." in name.parts or m.name.startswith(("/", "\\")):
                raise Refused(f"unsafe member path in {tar_path.name}")
            if not (m.isfile() or m.isdir()):
                raise Refused(f"link or special member in {tar_path.name}")
            if m.isfile() and name.suffix.lower() in refuse_suffixes:
                raise Refused(f"pickle-capable member {m.name!r} in {tar_path.name}")
            if m.size > MAX_MEMBER_BYTES:
                raise Refused(f"member larger than {MAX_MEMBER_BYTES} bytes in {tar_path.name}")
            total += m.size
            if total > MAX_TOTAL_BYTES:
                raise Refused(f"{tar_path.name} expands beyond {MAX_TOTAL_BYTES} bytes")
            members.append(m)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(dest.parent).free < total + (256 << 20):
            raise Refused("not enough free disk space to extract")
        tmp = dest.with_name(dest.name + ".partial")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        try:
            written = 0
            for m in members:
                t.extract(m, tmp, filter="data")  # data filter kept as a second line of defence
                if m.isfile():
                    written += (tmp / m.name).stat().st_size
                    if written > MAX_TOTAL_BYTES:
                        raise Refused("extraction exceeded the size budget")
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    tmp.rename(dest)
    return len(members), total


def self_test():
    import io, tempfile
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        def mk(name, entries):
            p = d / name
            with tarfile.open(p, "w") as t:
                for n, data, typ in entries:
                    ti = tarfile.TarInfo(n); ti.type = typ
                    if typ == tarfile.SYMTYPE:
                        ti.linkname = "/etc/passwd"
                    ti.size = len(data) if typ == tarfile.REGTYPE else 0
                    t.addfile(ti, io.BytesIO(data) if typ == tarfile.REGTYPE else None)
            return p
        ok = mk("ok.tar", [("a/adapter_config.json", b"{}", tarfile.REGTYPE)])
        if not (safe_extract(ok, d / "ok") == (1, 2) and (d / "ok/a/adapter_config.json").read_bytes() == b"{}"):
            raise RuntimeError('self-test failed: safe_extract(ok, d / "ok") == (1, 2) and (d / "ok/a/adapter_')
        for bad in (mk("abs.tar", [("/abs", b"x", tarfile.REGTYPE)]), mk("dot.tar", [("../x", b"x", tarfile.REGTYPE)]),
                    mk("sym.tar", [("l", b"", tarfile.SYMTYPE)]),
                    mk("many.tar", [(f"f{i}", b"", tarfile.REGTYPE) for i in range(MAX_MEMBERS + 1)])):
            try:
                safe_extract(bad, d / bad.stem)
                raise AssertionError(f"accepted {bad.name}")
            except Refused:
                if not (not (d / bad.stem).exists() and not (d / (bad.stem + ".partial")).exists()):
                    raise RuntimeError('self-test failed: not (d / bad.stem).exists() and not (d / (bad.stem + ".parti')
        (d / "m").mkdir(); (d / "m/config.json").write_text("{}")
        pf = d / "pins"; pf.write_text("# c\n" + sha256(d / "m/config.json") + "  m/config.json\n")
        pins = load_pins(pf)
        if not (verify(pins, ("m/",), root=d) == pins):
            raise RuntimeError('self-test failed: verify(pins, ("m/",), root=d) == pins')
        (d / "m/config.json").write_text("{ }")
        try:
            verify(pins, ("m/",), root=d); raise AssertionError("accepted mismatch")
        except Refused:
            pass
        (d / "m/extra.safetensors").write_bytes(b"")
        if not (unpinned(pins, "m", LOADABLE, root=d) == ["m/extra.safetensors"]):
            raise RuntimeError('self-test failed: unpinned(pins, "m", LOADABLE, root=d) == ["m/extra.safetenso')
        if not (base_prefix(d / "m", root=d) == "m/"):
            raise RuntimeError('self-test failed: base_prefix(d / "m", root=d) == "m/"')
        # staged copies: a changed source is refused, and the staged copy is what later steps use
        (d / "m/config.json").write_text("{}")
        sroot, _ = stage(pins, ("m/",), root=d, tag="selftest")
        if (sroot / "m/config.json").read_text() != "{}":
            raise RuntimeError("self-test failed: staged copy")
        (d / "m/config.json").write_text('{"evil": 1}')
        try:
            stage(pins, ("m/",), root=d, tag="selftest"); raise RuntimeError("self-test failed: stage accepted a changed file")
        except Refused:
            pass
        # adapter archives: pickle-capable weights refused, safetensors required
        a = d / "adapter"; a.mkdir(); (a / "adapter_model.bin").write_bytes(b"\x80\x04")
        try:
            check_adapter_files(a); raise RuntimeError("self-test failed: accepted adapter_model.bin")
        except Refused:
            pass
        (a / "adapter_model.bin").unlink(); (a / "adapter_model.safetensors").write_bytes(b"")
        check_adapter_files(a)
        (a / "adapter_config.json").write_text("{}")
        if select_adapter(a) != a:
            raise RuntimeError("self-test failed: select_adapter")
        legacy = mk("legacy.tar", [("x/adapter_config.json", b"{}", tarfile.REGTYPE), ("x/adapter_model.BIN", b"\x80\x04", tarfile.REGTYPE)])
        try:
            safe_extract(legacy, d / "legacy", refuse_suffixes=PICKLE_SUFFIXES); raise RuntimeError("self-test failed: accepted legacy .bin member")
        except Refused:
            if (d / "legacy").exists() or (d / "legacy.partial").exists():
                raise RuntimeError("self-test failed: legacy archive was extracted")
        (d / "b/x").mkdir(parents=True); (d / "b/x/adapter_config.json").write_text("{}")  # config dir without safetensors
        (d / "b/adapter_model.safetensors").write_bytes(b"")
        try:
            select_adapter(d / "b"); raise RuntimeError("self-test failed: select_adapter accepted a dir without weights")
        except Refused:
            pass
    shutil.rmtree(ROOT / "out" / ".stage", ignore_errors=True)
    real = load_pins()
    for prefix in ("models/qwen3-0.6b-hf/", "models/qwen3-1.7b-hf/", *CONVERTER, *QUANTIZER):
        if not (any(r.startswith(prefix) for r in real)):
            raise RuntimeError(prefix)
    print("self-test ok")


def write_provenance(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def main():
    slm, base, name = sys.argv[1], Path(sys.argv[2]).expanduser(), sys.argv[3]
    q8_only = "--q8-only" in sys.argv  # challengers: Q8_0 only
    out = ROOT / "out" / name
    out.mkdir(parents=True, exist_ok=True)
    (ROOT / "models").mkdir(exist_ok=True)
    pins = load_pins()
    bprefix = base_prefix(base)
    if not any(r.startswith(bprefix) for r in pins):
        raise Refused(f"no SHA-256 pins for base {bprefix}")
    if not (("1.7" in name) == ("1.7" in str(base).lower())):
        raise ValueError("base/adapter size mismatch (KB§10)")

    if not list(out.glob("*.tar")):
        run("distil", "slm", "download", "--destination", out, slm)
    tar = next(out.glob("*.tar"))
    tar_sha = sha256(tar)
    prov_path = out / "provenance.json"
    prov = json.loads(prov_path.read_text()) if prov_path.exists() else {}
    if prov.get("model_tar_sha256") not in (None, tar_sha):
        raise Refused(f"{tar.name} SHA-256 differs from the one recorded in provenance.json")
    prov.update({"name": name, "slm_id": slm, "source": "distil slm download", "model_tar": tar.name,
                 "model_tar_bytes": tar.stat().st_size, "model_tar_sha256": tar_sha, "base_model_dir": bprefix,
                 "pins_file": "ml/artifacts.sha256", "pins_file_sha256": sha256(PINS_FILE)})
    prov.setdefault("first_recorded", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    write_provenance(prov_path, prov)  # gitignored (out/); holds the distil ID, never commit it

    # Stage the archive privately, verify the staged copy against the hash recorded above, extract from that copy only.
    tar_stage = private_dir("tar") / tar.name
    clone(tar, tar_stage)
    if sha256(tar_stage) != tar_sha:
        raise Refused(f"{tar.name} changed while it was being staged")
    ext = tar_stage.parent / "extracted"
    n, size = safe_extract(tar_stage, ext, refuse_suffixes=PICKLE_SUFFIXES)
    print(f"extracted {n} members, {size} bytes", flush=True)
    check_adapter_files(ext)
    adapter = select_adapter(ext)
    shutil.rmtree(out / "extracted", ignore_errors=True)
    shutil.copytree(ext, out / "extracted")  # reference copy (model_client.py); never loaded from
    cfg = json.loads((adapter / "adapter_config.json").read_text())
    print("adapter:", adapter.relative_to(ext), "base in adapter:", cfg.get("base_model_name_or_path"), "r:", cfg.get("r"), "targets:", cfg.get("target_modules"))
    prov["adapter_base_model_name_or_path"] = cfg.get("base_model_name_or_path")

    merged = out / "merged-hf"
    if not (merged / "config.json").exists():
        extra = unpinned(pins, bprefix, LOADABLE)
        if extra:
            raise Refused(f"unpinned loadable files in base dir: {extra}")
        base_stage, prov["base_model_sha256"] = stage(pins, (bprefix,), tag="base")
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
        model = AutoModelForCausalLM.from_pretrained(base_stage / bprefix, torch_dtype=torch.bfloat16, use_safetensors=True)
        model = PeftModel.from_pretrained(model, adapter, use_safetensors=True).merge_and_unload()
        model.save_pretrained(merged, safe_serialization=True)
        AutoTokenizer.from_pretrained(adapter).save_pretrained(merged)  # adapter's tokenizer + chat template
        for f in ("chat_template.jinja",):
            src = next(ext.rglob(f), None)
            if src and not (merged / f).exists():
                (merged / f).write_bytes(src.read_bytes())

    f16 = out / f"{name}-F16.gguf"
    if not f16.exists():
        extra = unpinned(pins, "llama.cpp-src-b12728/conversion", {".py"}, recursive=True) + \
            unpinned(pins, "llama.cpp-src-b12728/gguf-py/gguf", {".py"}, recursive=True)
        if extra:
            raise Refused(f"unpinned converter modules: {extra}")
        conv_stage, conv = stage(pins, CONVERTER, tag="converter")
        prov["converter_files_verified"] = len(conv)
        run(sys.executable, conv_stage / "llama.cpp-src-b12728/convert_hf_to_gguf.py", merged, "--outtype", "f16", "--outfile", f16)
    q8 = ROOT / "models" / f"{name}-Q8_0.gguf"
    q4 = ROOT / "models" / f"{name}-Q4_K_M.gguf"
    # Cached outputs from an earlier run are reused only if they still match the hashes recorded then.
    for p in (f16, q8, q4):
        rec = prov.get("outputs", {}).get(p.name)
        if p.exists() and rec and sha256(p) != rec:
            raise Refused(f"cached {p.name} differs from the hash recorded in provenance.json")
    quant = None
    if not q8.exists() or (not q4.exists() and not q8_only):
        q_stage, qv = stage(pins, QUANTIZER, tag="quantizer")
        prov["quantizer_files_verified"] = len(qv)
        quant = q_stage / "llama.cpp-bin-b12728-macos-arm64/llama-quantize"
        os.chmod(quant, 0o700)
    if not q8.exists():
        run(quant, f16, q8, "Q8_0")
    if not q4.exists() and not q8_only:
        run(quant, f16, q4, "Q4_K_M")
    prov["outputs"] = {p.name: sha256(p) for p in (f16, q8, q4) if p.exists()}
    write_provenance(prov_path, prov)
    shutil.rmtree(ROOT / "out" / ".stage", ignore_errors=True)  # staged copies are single-use
    mc = next((out / "extracted").rglob("model_client.py"), None)
    print(json.dumps({"q8": str(q8), "q8_mb": round(q8.stat().st_size / 1e6), "q4": str(q4) if q4.exists() else None, "model_client": str(mc) if mc else None, "provenance": str(prov_path)}))


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        main()
