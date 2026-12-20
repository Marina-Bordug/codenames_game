"""Run once per version, passing the target project root and output JSON."""
import argparse
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

cli = argparse.ArgumentParser()
cli.add_argument("root", type=Path)
cli.add_argument("output", type=Path)
cli.add_argument("--port", type=int, default=11434)
cli.add_argument("--repeat", type=int, default=1)
args = cli.parse_args()
sys.path.insert(0, str(args.root.resolve()))
from student import strategy as st
from support import llm

import runpy
base = runpy.run_path(str(Path(__file__).parent / "test_bot.py"))["boards"]
model = "qwen2.5:1.5b"
url = f"http://127.0.0.1:{args.port}/api/generate"
rows = []
fallback = st._fallback_clue

def track(*a, **kw):
    row["fallback"] += 1
    return fallback(*a, **kw)

def ask(prompt, *, timeout=20, **kw):
    data = dict(model=model, prompt=prompt, stream=False, options=dict(seed=42, temperature=0))
    row["requests"] += 1
    with urlopen(Request(url, json.dumps(data).encode(), {"Content-Type":"application/json"}), timeout=timeout) as res:
        response = json.load(res)["response"]
    row["responses"].append(response)
    return response

st._fallback_clue = track
llm.ask = ask
row = dict(requests=0, responses=[])
ask("Напиши ОК", timeout=120)
for i in range(args.repeat):
    for name, board in base.items():
        row = dict(board=name, run=i, requests=0, fallback=0, responses=[])
        t = time.perf_counter()
        try:
            row["answer"] = st.get_clue(board)
        except Exception as exc:
            row["error"] = str(exc)
        row["seconds"] = round(time.perf_counter()-t, 4)
        rows.append(row)
        args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
        print(name, row.get("answer"), row["seconds"], flush=True)
