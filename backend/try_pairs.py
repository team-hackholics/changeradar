"""Reads the made-up notice pairs with the real AI, and checks all five fields of each notice.

    python try_pairs.py

Saved answers are turned off, so this makes 20 real AI calls. The answers are in samples/test_pairs.json.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor

from try_reader import make_pdf  # also loads backend/.env

import reader
import store


def problems(lines: list[str], notice_type: str, expected: dict) -> tuple[str, list[str]]:
    got = reader.extract(reader.read_pdf(make_pdf(lines)), use_cache=False)
    if got["notice_type"] != notice_type:
        return got["provider"], [f"type: got {got['notice_type']!r}, expected {notice_type!r}"]
    bad = []
    for name, wanted in expected.items():
        found = got["fields"][name]
        value = "vague" if found and found["vague"] else found and found["value"]
        same = sorted(value) == sorted(wanted) if isinstance(value, list) and isinstance(wanted, list) else value == wanted
        if not same:
            bad.append(f"{name}: got {value!r}, expected {wanted!r}, line {found and found['quote']!r}")
    return got["provider"], bad


def main() -> int:
    file = json.loads((store.SAMPLES / "test_pairs.json").read_text(encoding="utf-8"))
    notices = [(f"old notice, {name}", old["lines"], old.get("notice_type", "placement"), old["fields"]) for name, old in file["old_notices"].items()]
    for number, pair in enumerate(file["pairs"], 1):
        old = file["old_notices"][pair["old"]]
        expected = {**old["fields"], **pair["changed"]}
        notices.append((f"{number}. {pair['name']}", pair["new"], old.get("notice_type", "placement"), expected))

    # Three at a time, to stay inside the free limits.
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda notice: problems(*notice[1:]), notices))
    for (name, *_), (provider, bad) in zip(notices, results):
        print(f"{'WRONG' if bad else 'right'} ({provider}) {name}", *bad, sep="\n        " if bad else "")
    wrong = sum(bool(bad) for _, bad in results)
    print("PASSED" if not wrong else f"{wrong} of {len(notices)} notices read wrongly")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
