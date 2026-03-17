"""
build_large_dataset.py
======================
Pulls Marketing & Sales data from Hugging Face public datasets,
normalises them to {instruction, input, output} format,
and writes a single merged JSONL file ready for SFTTrainer.

Run locally or in Colab:
    python build_large_dataset.py

Output:  marketing_sales_large.jsonl
"""

import json
import random
from pathlib import Path
from datasets import load_dataset, concatenate_datasets

OUTPUT_FILE = "marketing_sales_large.jsonl"
MAX_PER_SOURCE = 2000          # cap per dataset so we don't OOM
MIN_OUTPUT_LEN = 30            # throw away very short outputs
SEED = 42
random.seed(SEED)

# ─────────────────────────────────────────────────────────────────────────────
# DATASET SOURCES  (all free, no auth required)
# ─────────────────────────────────────────────────────────────────────────────
# Each entry:  (hf_path, subset_or_None, split, converter_fn)
# converter_fn receives one row-dict and returns {instruction, input, output}
#              or None to skip
# ─────────────────────────────────────────────────────────────────────────────

def _clean(text):
    """Strip and normalise whitespace."""
    return " ".join(str(text).split()).strip()


# ── 1. Alpaca-style general dataset (filtered for marketing/sales rows) ──────
def convert_alpaca(row):
    inst = _clean(row.get("instruction", ""))
    inp  = _clean(row.get("input", ""))
    out  = _clean(row.get("output", ""))
    if not inst or not out or len(out) < MIN_OUTPUT_LEN:
        return None
    keywords = ["market", "sales", "advertis", "brand", "customer", "email",
                 "campaign", "seo", "social media", "product launch", "lead",
                 "conversion", "pitch", "copywrite", "tagline", "content"]
    haystack = (inst + " " + out).lower()
    if not any(k in haystack for k in keywords):
        return None
    return {"instruction": inst, "input": inp, "output": out}


# ── 2. Open-Platypus (reasoning + writing, filter marketing) ─────────────────
def convert_platypus(row):
    inst = _clean(row.get("instruction", ""))
    out  = _clean(row.get("output", ""))
    if not inst or not out or len(out) < MIN_OUTPUT_LEN:
        return None
    keywords = ["market", "sales", "advertis", "brand", "customer", "email",
                 "campaign", "social media", "product", "seo", "pitch", "lead"]
    haystack = (inst + " " + out).lower()
    if not any(k in haystack for k in keywords):
        return None
    return {"instruction": inst, "input": "", "output": out}


# ── 3. Synthetic marketing QA (Rohan07) ──────────────────────────────────────
def convert_rohan(row):
    q = _clean(row.get("question", row.get("input", row.get("prompt", ""))))
    a = _clean(row.get("answer", row.get("output", row.get("response", ""))))
    if not q or not a or len(a) < MIN_OUTPUT_LEN:
        return None
    return {"instruction": q, "input": "", "output": a}


# ── 4. Sales conversations (B2B) ─────────────────────────────────────────────
def convert_sales(row):
    # Typical sales datasets have "dialog" lists
    dialog = row.get("dialog", row.get("conversation", []))
    if len(dialog) < 2:
        return None
    # Turn first turn into instruction, last into output
    inst = _clean(dialog[0] if isinstance(dialog[0], str) else dialog[0].get("text",""))
    out  = _clean(dialog[-1] if isinstance(dialog[-1], str) else dialog[-1].get("text",""))
    if not inst or not out or len(out) < MIN_OUTPUT_LEN:
        return None
    return {"instruction": "Continue this sales conversation:", "input": inst, "output": out}


SOURCES = [
    # (path,  config,   split,   converter,        max_rows)
    ("tatsu-lab/alpaca",                 None,  "train", convert_alpaca,    5000),
    ("garage-bAInd/Open-Platypus",       None,  "train", convert_platypus,  5000),
    ("Rohan07/Marketing-dataset",        None,  "train", convert_rohan,     MAX_PER_SOURCE),
]


# ─────────────────────────────────────────────────────────────────────────────
def load_and_convert(path, config, split, converter, max_rows):
    print(f"\n📥 Loading: {path} …")
    try:
        ds = load_dataset(path, config, split=split, trust_remote_code=True)
    except Exception as e:
        print(f"   ⚠️  Skipped ({e})")
        return []

    rows = []
    indices = list(range(len(ds)))
    random.shuffle(indices)
    for i in indices:
        if len(rows) >= max_rows:
            break
        converted = converter(ds[i])
        if converted:
            rows.append(converted)

    print(f"   ✅ {len(rows)} examples kept")
    return rows


def main():
    all_rows = []
    for (path, config, split, converter, max_rows) in SOURCES:
        all_rows.extend(load_and_convert(path, config, split, converter, max_rows))

    random.shuffle(all_rows)
    print(f"\n📊 Total examples: {len(all_rows)}")

    out_path = Path(OUTPUT_FILE)
    with out_path.open("w", encoding="utf-8") as f:
        for row in all_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"✅ Dataset saved to: {out_path.resolve()}")
    print(f"   First example preview:")
    print(json.dumps(all_rows[0], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
