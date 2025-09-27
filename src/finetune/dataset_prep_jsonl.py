import os
import json
import random
from pathlib import Path

# ==============================================================
# Utility save ke JSONL
# ==============================================================
def save_jsonl(dataset, out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for ex in dataset:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")
    print(f"[OK] {len(dataset)} → {out_path}")

# ==============================================================
# Split dataset jadi train/eval/val
# ==============================================================
def split_file(input_path, output_name, eval_ratio=0.05, val_ratio=0.02):
    if not os.path.exists(input_path):
        print(f"[WARN] File not found: {input_path}")
        return

    # Load semua record, skip baris kosong
    with open(input_path, "r", encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]

    n_total = len(records)
    if n_total == 0:
        print(f"[WARN] File kosong: {input_path}")
        return

    n_eval = max(1, int(n_total * eval_ratio))
    n_val = max(1, int(n_total * val_ratio))

    # Shuffle supaya random
    random.seed(42)
    random.shuffle(records)

    eval_set = records[:n_eval]
    val_set = records[n_eval:n_eval+n_val]

    # Paths
    base_dir = Path("data/processed")
    eval_out = base_dir / "evaluation" / f"evaluation_{output_name}.jsonl"
    val_out = base_dir / "validation" / f"validation_{output_name}.jsonl"

    # Save
    save_jsonl(eval_set, eval_out)
    save_jsonl(val_set, val_out)

# ==============================================================
# Main pipeline
# ==============================================================
def main():
    raw_dir = Path("data/processed")  # <--- dataset matang lo ada di sini

    mapping = {
        "instruction": raw_dir / "instruction.jsonl",
        "completion": raw_dir / "completion.jsonl",
        "chat": raw_dir / "chat.jsonl",
        "wizardcoder": raw_dir / "wizardcoder.jsonl",
        "evolinstruct": raw_dir / "evolinstruct.jsonl",
    }

    for name, path in mapping.items():
        split_file(str(path), name)

if __name__ == "__main__":
    main()
