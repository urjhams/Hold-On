"""Replay local_test through llama-server with the app's settings (KA§7, KB§11).

Usage:
  python -I ml/replay_llama.py --model <gguf> --out ml/results/<name>.local_test-v2.jsonl [--parity] [--port 0]

Starts llama-server (-c 512 -np 1) on 127.0.0.1 and a random free port, waits for /health, checks that the
endpoint is served by OUR child (listener PID via lsof == child PID, /props model_path == --model; fails closed), optionally checks prompt parity
(ml/prompt.chat_prompt vs POST /apply-template, enable_thinking=false) for every row,
then sends one /completion per row: label grammar, temperature 0, top_k 1, n_predict 8, cache_prompt false.
Result file holds NO message text and NO prompts: id, pred, raw, latency_ms, token counts, error.
"""
import argparse, json, os, socket, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml"))
from prompt import LABELS, chat_prompt  # noqa: E402

SERVER = "/Users/quandinh/Downloads/bbh-cache/llama.cpp-bin-b12728-macos-arm64/llama-server"
GRAMMAR = "root ::= " + " | ".join(f'"{l}"' for l in LABELS)
N_CTX = 512


def post(url, body, timeout=120):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def free_port():
    """OS-assigned free loopback port (Aikido: no fixed, guessable port another local process could pre-bind)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def verify_child(base, port, proc, model):
    """Fail closed unless the process listening on 127.0.0.1:port is the llama-server we started, serving --model.
    Aikido: a local process could otherwise answer /health first, receive the replay prompts and forge labels."""
    if proc.poll() is not None:
        raise SystemExit(f"llama-server exited with {proc.returncode}")
    try:
        pids = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", f"-iTCP@127.0.0.1:{port}", "-sTCP:LISTEN", "-t"],
                              capture_output=True, text=True, timeout=10).stdout.split()
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SystemExit(f"cannot verify the llama-server listener ({type(e).__name__}): refusing to send data")
    if not pids or set(pids) != {str(proc.pid)}:
        raise SystemExit(f"port {port} is not served (only) by our llama-server (pid {proc.pid}): refusing to send data")
    with urllib.request.urlopen(base + "/props", timeout=5) as r:
        served = json.loads(r.read()).get("model_path")
    if not served or os.path.realpath(served) != os.path.realpath(model):
        raise SystemExit("llama-server /props model_path does not match --model: refusing to send data")


def wait_health(base, proc, secs=120):
    t0 = time.time()
    while time.time() - t0 < secs:
        if proc.poll() is not None:
            raise SystemExit(f"llama-server exited with {proc.returncode}")
        try:
            with urllib.request.urlopen(base + "/health", timeout=2) as r:
                if json.loads(r.read()).get("status") == "ok":
                    return
        except Exception:
            pass
        time.sleep(0.5)
    raise SystemExit("llama-server not healthy in time")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--test", default=str(ROOT / "data/private/local_test.jsonl"))
    ap.add_argument("--system", default=str(ROOT / "ml/job/job_description.json"))
    ap.add_argument("--port", type=int, default=0, help="0 (default) = random free loopback port")
    ap.add_argument("--parity", action="store_true", help="check chat_prompt vs /apply-template for every row")
    ap.add_argument("--parity-only", action="store_true")
    a = ap.parse_args()

    system = json.loads(Path(a.system).read_text())["task_description"]
    rows = [json.loads(l) for l in Path(a.test).read_text().splitlines() if l.strip()]
    out = Path(a.out)
    if not a.parity_only and out.exists():
        raise SystemExit(f"{out} exists: a baseline runs once, not overwriting")

    port = a.port or free_port()
    base = f"http://127.0.0.1:{port}"
    log = open(out.with_suffix(".server.log") if not a.parity_only else os.devnull, "w")
    proc = subprocess.Popen([SERVER, "-m", a.model, "-c", str(N_CTX), "-np", "1", "--host", "127.0.0.1", "--port", str(port)],
                            stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_health(base, proc)
        verify_child(base, port, proc, a.model)
        if a.parity or a.parity_only:
            bad = []
            for r in rows:
                msgs = [{"role": "system", "content": system}, {"role": "user", "content": r["user"]}]
                ref = post(base + "/apply-template", {"messages": msgs, "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
                if ref != chat_prompt(system, r["user"]):
                    bad.append(r["id"])
            print(f"parity {len(rows) - len(bad)}/{len(rows)}" + (f" differing ids: {bad[:10]}" if bad else ""))
            if bad:
                raise SystemExit("parity failed")
        if a.parity_only:
            return
        out.parent.mkdir(parents=True, exist_ok=True)
        over = []
        with out.open("w") as f:
            for i, r in enumerate(rows):
                rec = {"id": r["id"], "pred": None, "raw": None, "latency_ms": None,
                       "prompt_tokens": None, "completion_tokens": None, "error": None}
                t0 = time.perf_counter()
                try:
                    res = post(base + "/completion", {"prompt": chat_prompt(system, r["user"]), "grammar": GRAMMAR,
                                                     "temperature": 0, "top_k": 1, "n_predict": 8, "cache_prompt": False})
                    rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                    raw = res.get("content", "")
                    rec["raw"] = raw
                    rec["pred"] = raw.strip() if raw.strip() in LABELS else None
                    rec["prompt_tokens"] = res.get("tokens_evaluated") or res.get("timings", {}).get("prompt_n")
                    rec["completion_tokens"] = res.get("tokens_predicted") or res.get("timings", {}).get("predicted_n")
                    if res.get("truncated"):
                        rec["error"] = "truncated"
                    if rec["prompt_tokens"] and rec["prompt_tokens"] + 8 > N_CTX:
                        over.append(r["id"])
                except Exception as e:  # record and move on, no retry needed locally
                    rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                    rec["error"] = f"{type(e).__name__}: {e}"[:300]
                f.write(json.dumps(rec) + "\n")
                if (i + 1) % 50 == 0:
                    verify_child(base, port, proc, a.model)  # still our child on that port
                    print(f"{i + 1}/{len(rows)}", flush=True)
        errs = sum(1 for l in out.read_text().splitlines() if json.loads(l)["error"])
        mx = max((json.loads(l)["prompt_tokens"] or 0) for l in out.read_text().splitlines())
        print(f"done {len(rows)} rows, errors {errs}, max prompt tokens {mx}")
        if over:
            raise SystemExit(f"FAIL: {len(over)} prompts exceed n_ctx {N_CTX} (prompt+8): {over[:10]}")
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
