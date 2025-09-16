import os
import json
import argparse
import pandas as pd
from sklearn.model_selection import train_test_split

def prepare_dataset(input_path, output_dir, test_size=0.1, seed=42):
    os.makedirs(output_dir, exist_ok=True)

    # Contoh: dataset Q&A berbentuk CSV (question, answer)
    df = pd.read_csv(input_path)

    # Bersihin data kosong
    df = df.dropna(subset=["question", "answer"])

    # Split train/test
    train_df, eval_df = train_test_split(df, test_size=test_size, random_state=seed)

    # Simpan ke JSONL format
    def save_jsonl(df, filename):
        with open(filename, "w", encoding="utf-8") as f:
            for _, row in df.iterrows():
                record = {
                    "prompt": row["question"],
                    "completion": row["answer"]
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    save_jsonl(train_df, os.path.join(output_dir, "train.jsonl"))
    save_jsonl(eval_df, os.path.join(output_dir, "eval.jsonl"))

    print(f"Dataset siap! train.jsonl & eval.jsonl disimpan di {output_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, required=True, help="Path ke dataset mentah (CSV)")
    parser.add_argument("--output", type=str, default="data/processed", help="Folder output dataset")
    args = parser.parse_args()

    prepare_dataset(args.input, args.output)
