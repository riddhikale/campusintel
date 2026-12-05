import csv
import sys
import time
from pathlib import Path

from pipeline.extract_llm import LLMUnavailable, extract_rows
from pipeline.extract_rules import canon_branch, extract_rows_rules
from pipeline.pdf_text import PAGE_BREAK


def key(r):
    return (canon_branch(r["branch"]), r["academic_year"], r["metric"])


def load_gold(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return {key(r): float(r["value"]) for r in csv.DictReader(f)}


def score(name, rows, gold):
    got = {key(r): float(r["value"]) for r in rows}
    correct = [k for k, v in gold.items() if k in got and abs(got[k] - v) < 0.005]
    wrong = [k for k, v in gold.items() if k in got and abs(got[k] - v) >= 0.005]
    missing = [k for k in gold if k not in got]
    extras = [k for k in got if k not in gold]
    print(f"\n=== {name} ===")
    print(f"Accuracy: {len(correct)}/{len(gold)} = {100 * len(correct) / len(gold):.1f}%")
    print(f"Wrong value: {len(wrong)} | Missing: {len(missing)} | Extra (not in answer key): {len(extras)}")
    for k in wrong:
        print("  WRONG  ", k, "expected", gold[k], "got", got[k])
    for k in missing:
        print("  MISSING", k)
    for k in extras:
        print("  EXTRA  ", k, got[k])


def main(text_path, gold_path):
    text = Path(text_path).read_text(encoding="utf-8")
    gold = load_gold(gold_path)

    score("Rule-based baseline", extract_rows_rules(text), gold)

    llm_rows = []
    chunks = [c for c in text.split(PAGE_BREAK) if c.strip()]
    try:
        for i, chunk in enumerate(chunks, 1):
            print(f"\nSending chunk {i}/{len(chunks)} to Gemini...", flush=True)
            good, rejected = extract_rows(chunk)
            llm_rows += good
            print(f"  got {len(good)} valid rows, {len(rejected)} rejected", flush=True)
            time.sleep(4)  # stay under the free-tier rate limit
        score("Gemini extractor", llm_rows, gold)
    except LLMUnavailable as err:
        print("\nGemini unavailable, try again later:", err)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])