"""Compare reserve behavior in isolation with a fixed, shuffled vocabulary."""
import json
import random
import runpy
import statistics
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from student.strategy import _fallback_clue
from student.clue_rules import validate_clue

boards = runpy.run_path(str(Path(__file__).parent / "test_bot.py"))["boards"]
words = sorted({w for b in boards.values() for w in b["all"]})
rng = random.Random(42)
times = []
errors = 0
for _ in range(100):
    cards = rng.sample(words, 25)
    b = dict(ours=cards[:9], opponents=cards[9:17], neutral=cards[17:24],
             assassin=cards[24:], all=cards)
    t = perf_counter()
    try:
        result = _fallback_clue(b)
    except ValueError:
        errors += 1
    else:
        validate_clue(result, b)
    times.append((perf_counter()-t)*1000)

print(json.dumps(dict(fields=len(times), refusals=errors, mean_ms=statistics.mean(times),
                      median_ms=statistics.median(times), p95_ms=sorted(times)[94])))
