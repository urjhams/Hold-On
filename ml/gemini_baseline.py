"""Gemini cloud baseline on local_test (CLAUDE.md §8, §11b). Runs ONCE per test-set version.

Usage:
  python -I ml/gemini_baseline.py                 # pick model, run every row once, save results + meta
  python -I ml/gemini_baseline.py --model <id>    # force a model id
  python -I ml/gemini_baseline.py --dry-run       # no network: build requests, check key parsing and output format
  python -I ml/gemini_baseline.py --model <id> --thinking default   # send NO thinkingConfig (model's default thinking)

Key: GEMINI_API_KEY parsed from .local/keys.env inside Python, sent only in the x-goog-api-key header,
never printed or written. One request per row, at most 2 retries per row (backoff), sequential, <= 2 req/s.
Result file holds NO message text and NO prompts.
"""
import argparse, datetime, json, re, statistics, sys, time
import urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml"))
from prompt import LABELS  # noqa: E402

API = "https://generativelanguage.googleapis.com/v1beta"
KEYS = ROOT / ".local/keys.env"
MAX_RETRIES = 2
MIN_INTERVAL = 0.5  # seconds between request starts (<= 2 req/s)
# USD per 1M tokens (text, prompts <= 200k), list prices; thinking tokens bill as output. Unknown model -> tokens only.
PRICES = {"gemini-3.1-pro": (2.00, 12.00), "gemini-3-pro": (2.00, 12.00), "gemini-2.5-pro": (1.25, 10.00), "gemini-2.5-flash": (0.30, 2.50)}


def load_key():
    if not KEYS.exists():
        return None
    for line in KEYS.read_text().splitlines():
        m = re.match(r"\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*['\"]?([^'\"\s#]*)", line)
        if m and m.group(1):
            return m.group(1)
    return None


def call(method, url, key, body=None, timeout=120):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None,
                                 {"x-goog-api-key": key, "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def version(name):
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
    return float(m.group(1)) if m else 0.0


EXCLUDE = ("tts", "image", "audio", "live", "embedding", "computer-use", "robotics", "native", "exp", "learnlm", "gemma", "nano")


def pick_model(models):
    cands = [m for m in models if "generateContent" in m.get("supportedGenerationMethods", [])
             and m["name"].startswith("models/gemini-") and not any(x in m["name"] for x in EXCLUDE)]
    def rank(m):
        n = m["name"]
        tier = 2 if "-pro" in n else 1 if "-flash" in n and "lite" not in n else 0
        return (tier, version(n), "preview" not in n, "latest" not in n, len(n) * -1)
    cands.sort(key=rank, reverse=True)
    return cands


def thinking_config(model_id, meta):
    """Lowest allowed thinking setting. Gemini 3: thinkingLevel (pro: 'low' is the lowest; flash: 'minimal').
    Gemini 2.5 pro: budget cannot be 0, minimum 128. 2.5 flash: 0 turns thinking off."""
    if not meta.get("thinking", "gemini-2.5" in model_id or version(model_id) >= 3):
        return None
    if version(model_id) >= 3:
        return {"thinkingLevel": "low" if "-pro" in model_id else "minimal"}
    if "2.5-pro" in model_id:
        return {"thinkingBudget": 128}
    return {"thinkingBudget": 0}


def request_body(system, user, mime, think):
    gc = {"temperature": 0, "responseMimeType": mime,
          "responseSchema": {"type": "STRING", "enum": list(LABELS)}}
    if think:
        gc["thinkingConfig"] = think
    return {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": gc}


def parse_label(resp):
    try:
        parts = resp["candidates"][0]["content"]["parts"]
        txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    except (KeyError, IndexError):
        return None, None
    raw = txt.strip()
    lab = raw.strip('"').strip()
    return (lab if lab in LABELS else None), raw[:100]


def price_for(model_id):
    for k, v in PRICES.items():
        if model_id.startswith(k):
            return k, v
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--test", default=str(ROOT / "data/private/local_test.jsonl"))
    ap.add_argument("--system", default=str(ROOT / "ml/job/job_description.json"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--thinking", choices=("lowest", "default"), default="lowest",
                    help="lowest = lowest allowed thinkingConfig (old behaviour); default = send no thinkingConfig at all")
    a = ap.parse_args()

    system = json.loads(Path(a.system).read_text())["task_description"]
    rows = [json.loads(l) for l in Path(a.test).read_text().splitlines() if l.strip()]

    if a.dry_run:
        b = request_body(system, rows[0]["user"], "text/x.enum", thinking_config("gemini-3-pro-preview", {"thinking": True}))
        if not (b["generationConfig"]["responseSchema"]["enum"] == list(LABELS) and b["generationConfig"]["temperature"] == 0):
            raise RuntimeError("dry-run check failed: enum schema or temperature")
        if not ("thinkingConfig" not in request_body(system, rows[0]["user"], "text/x.enum", None)["generationConfig"]):
            raise RuntimeError("dry-run check failed: thinkingConfig sent when disabled")
        if not (parse_label({"candidates": [{"content": {"parts": [{"text": "phishing"}]}}]})[0] == "phishing"):
            raise RuntimeError("dry-run check failed: parse_label plain label")
        if not (parse_label({"candidates": [{"content": {"parts": [{"text": '"normal"'}]}}]})[0] == "normal"):
            raise RuntimeError("dry-run check failed: parse_label quoted label")
        if not (parse_label({"candidates": [{"content": {"parts": [{"text": "x", "thought": True}, {"text": "money_bait"}]}}]})[0] == "money_bait"):
            raise RuntimeError("dry-run check failed: parse_label skips thought parts")
        if not (pick_model([{"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
                           {"name": "models/gemini-3-pro-preview", "supportedGenerationMethods": ["generateContent"]},
                           {"name": "models/gemini-3-pro-image-preview", "supportedGenerationMethods": ["generateContent"]},
                           {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]}])[0]["name"] == "models/gemini-3-pro-preview"):
            raise RuntimeError("dry-run check failed: pick_model ranking")
        print(f"dry-run ok: {len(rows)} rows, key {'present' if load_key() else 'MISSING'}, no request sent")
        return

    key = load_key()
    if not key:
        raise SystemExit("Gemini not run: key missing (.local/keys.env GEMINI_API_KEY empty or absent)")

    models = call("GET", f"{API}/models?pageSize=1000", key)["models"]
    cands = pick_model(models)
    if a.model:
        meta_m = next((m for m in models if m["name"] == f"models/{a.model}"), {})
    else:
        meta_m = cands[0]
    model_id = meta_m.get("name", f"models/{a.model}").split("/", 1)[1]
    print("candidates (best first):", [c["name"].split("/", 1)[1] for c in cands[:8]])
    print("model:", model_id, "(listed by models.list)" if meta_m else "(NOT in models.list)")

    out = ROOT / f"ml/results/gemini-{model_id}.local_test-v2.jsonl"
    if out.exists():
        raise SystemExit(f"{out} exists: a baseline runs once, not overwriting")
    think = None if a.thinking == "default" else thinking_config(model_id, meta_m)
    thinking_desc = ("default (no thinkingConfig)" if a.thinking == "default"
                     else f"lowest allowed: {json.dumps(think)}" if think else "none (model has no thinking)")
    mime = "text/x.enum"
    mime_note = None
    url = f"{API}/models/{model_id}:generateContent"
    last = 0.0
    recs = []
    with out.open("w") as f:
        for i, r in enumerate(rows):
            rec = {"id": r["id"], "pred": None, "raw": None, "latency_ms": None, "prompt_tokens": None,
                   "completion_tokens": None, "thought_tokens": None, "total_tokens": None, "attempts": 0, "error": None}
            for attempt in range(MAX_RETRIES + 1):
                wait = MIN_INTERVAL - (time.time() - last)
                if wait > 0:
                    time.sleep(wait)
                last = time.time()
                rec["attempts"] = attempt + 1
                t0 = time.perf_counter()
                try:
                    resp = call("POST", url, key, request_body(system, r["user"], mime, think))
                    rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                    rec["pred"], rec["raw"] = parse_label(resp)
                    u = resp.get("usageMetadata", {})
                    rec["prompt_tokens"] = u.get("promptTokenCount")
                    rec["completion_tokens"] = u.get("candidatesTokenCount")
                    rec["thought_tokens"] = u.get("thoughtsTokenCount")
                    rec["total_tokens"] = u.get("totalTokenCount")
                    rec["error"] = None if rec["pred"] else f"unparsed: {resp.get('candidates', [{}])[0].get('finishReason')}"
                    break
                except urllib.error.HTTPError as e:
                    rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                    detail = e.read().decode("utf-8", "replace")[:300]
                    rec["error"] = f"HTTP {e.code}: {detail}"
                    if e.code == 400 and mime == "text/x.enum" and "mime" in detail.lower() and i == 0:
                        mime, mime_note = "application/json", "text/x.enum rejected; fell back to application/json enum schema"
                        print(mime_note)
                except Exception as e:
                    rec["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                    rec["error"] = f"{type(e).__name__}: {e}"[:300]
                if attempt < MAX_RETRIES:
                    time.sleep(2 * 2 ** attempt)
            f.write(json.dumps(rec) + "\n")
            f.flush()
            recs.append(rec)
            if (i + 1) % 25 == 0:
                print(f"{i + 1}/{len(rows)}", flush=True)

    ok = [x for x in recs if x["pred"]]
    lat = sorted(x["latency_ms"] for x in ok)
    tot = lambda k: sum(x[k] or 0 for x in recs)
    pk, pr = price_for(model_id)
    meta = {"model": model_id, "date": datetime.datetime.now().isoformat(timespec="seconds"),
            "test": "local_test-v2", "rows": len(rows), "answered": len(ok), "errors": len(recs) - len(ok),
            "settings": {"temperature": 0, "responseMimeType": mime, "responseSchema": "STRING enum of the 5 labels",
                         "thinking": thinking_desc, "thinkingConfig": think, "systemInstruction": "job_description.json task_description",
                         "max_retries_per_row": MAX_RETRIES, "min_interval_s": MIN_INTERVAL},
            "mime_note": mime_note,
            "latency_ms": {"mean": round(statistics.mean(lat), 1), "median": round(statistics.median(lat), 1),
                           "p95": round(lat[min(len(lat) - 1, int(0.95 * len(lat)))], 1)} if lat else None,
            "tokens": {"prompt": tot("prompt_tokens"), "output": tot("completion_tokens"),
                       "thoughts": tot("thought_tokens"), "total": tot("total_tokens")},
            "tokens_per_message_mean": {k: round(statistics.mean([x[f] for x in ok if x[f] is not None]), 1)
                                        if any(x[f] is not None for x in ok) else None
                                        for k, f in (("prompt", "prompt_tokens"), ("output", "completion_tokens"),
                                                     ("thoughts", "thought_tokens"), ("total", "total_tokens"))},
            "retries": sum(x["attempts"] - 1 for x in recs)}
    if pr:
        n = max(1, len(recs))
        cost = (tot("prompt_tokens") * pr[0] + (tot("completion_tokens") + tot("thought_tokens")) * pr[1]) / 1e6
        meta["cost_usd"] = {"price_basis": f"{pk} list price USD/1M in {pr[0]} out {pr[1]} (not from API, verify)",
                            "total": round(cost, 4), "per_message": round(cost / n, 6)}
    else:
        meta["cost_usd"] = "unknown (no reliable list price for this model)"
    (ROOT / f"ml/results/gemini-{model_id}.local_test-v2.meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: meta[k] for k in ("model", "answered", "errors", "retries", "latency_ms", "tokens", "tokens_per_message_mean")}))


if __name__ == "__main__":
    main()
