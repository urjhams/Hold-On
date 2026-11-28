"""Token budget check (KB§12): task_description <= 230, full prompt < 512.
Usage: python ml/token_count.py <hf_model_dir> <job_description.json> <rows.jsonl>"""
import json, sys
from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(sys.argv[1])
jd = json.load(open(sys.argv[2]))
system = {"role": "system", "content": jd["task_description"]}


def user(r):
    return r["messages"][0] if "messages" in r else {"role": "user", "content": r["user"]}


def n_prompt(r):
    text = tok.apply_chat_template([system, user(r)], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    return len(tok(text)["input_ids"])


rows = [json.loads(l) for l in open(sys.argv[3])]
print(json.dumps({"task_description_tokens": len(tok(jd["task_description"])["input_ids"]), "limit": 230,
                  "max_full_prompt_tokens": max(map(n_prompt, rows)), "n_ctx": 512}))
