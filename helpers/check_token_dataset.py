import json
from transformers import AutoTokenizer

# === Ganti sesuai kebutuhan ===
MODEL_PATH = "models/Qwen2.5-Coder-0.5B-Instruct"
DATASET_PATH = "data/processed/wizardcoder.jsonl"
OUTPUT_PATH = "data/dataset_chunked/wizard_dataset_checked.jsonl"
MAX_SEQ_LENGTH = 1024  # Sesuaikan sama trainer_config.json

tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH, use_fast=True)

def process_row(row, max_len):
    """
    Cek panjang token pada output, kalau > max_len → split ke beberapa row.
    """
    instruction_text = row.get("instruction", "")
    output_text = row.get("output", "")

    # Tokenisasi output
    tokens = tokenizer.encode(output_text)

    if len(tokens) <= max_len:
        return [row]  # Aman, langsung return

    chunks = []
    for idx, i in enumerate(range(0, len(tokens), max_len), start=1):
        part_tokens = tokens[i:i + max_len]
        part_text = tokenizer.decode(part_tokens)

        new_row = row.copy()

        # Instruction modif kalau bukan bagian pertama
        # if idx == 1:
        #     new_row["instruction"] = instruction_text
        # else:
        #     new_row["instruction"] = f"Bagian {idx} - {instruction_text}"
        new_row["instruction"] = f"Bagian {idx} - {instruction_text}"

        # Output diganti dengan chunk hasil split
        new_row["output"] = part_text

        chunks.append(new_row)

    return chunks


def main():
    total = 0
    split_rows = 0
    new_total = 0

    with open(DATASET_PATH, "r", encoding="utf-8") as f_in, \
         open(OUTPUT_PATH, "w", encoding="utf-8") as f_out:

        for line in f_in:
            row = json.loads(line)
            total += 1
            processed = process_row(row, MAX_SEQ_LENGTH)

            if len(processed) > 1:
                split_rows += 1

            for p in processed:
                f_out.write(json.dumps(p, ensure_ascii=False) + "\n")
                new_total += 1

    print("="*50)
    print(f"📊 Dataset Summary")
    print(f"   Total row asli       : {total}")
    print(f"   Row kepanjangan      : {split_rows}")
    print(f"   Total row hasil akhir: {new_total}")
    print(f"✅ Dataset sudah disimpan ke {OUTPUT_PATH}")
    print("="*50)


if __name__ == "__main__":
    main()
