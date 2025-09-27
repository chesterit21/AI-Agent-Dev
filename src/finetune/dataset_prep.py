import json
import os
import pandas as pd
from sklearn.model_selection import train_test_split
import glob

# ======================================================================================
# Functions for parsing and record creation
# ======================================================================================

def create_prompt(record):
    """
    Creates a structured prompt from the instruction-input-output format.
    """
    instruction = record.get("instruction", "")
    inp = record.get("input", "")
    
    title = record.get("title", "")
    if title:
        instruction = f"{title}\n\n{instruction}"

    if inp:
        return f"### Instruction:\n{instruction.strip()}\n\n### Input:\n{inp.strip()}\n\n### Response:"
    return f"### Instruction:\n{instruction.strip()}\n\n### Response:"

def json_to_records(json_obj):
    """
    Converts various JSON formats to the standard {prompt, completion} format.
    """
    if not isinstance(json_obj, dict):
        return []

    # Priority 0: Already in the correct format
    if "prompt" in json_obj and "completion" in json_obj:
        # Ensure completion is a string
        if not isinstance(json_obj["completion"], str):
            json_obj["completion"] = json.dumps(json_obj["completion"], indent=2, ensure_ascii=False)
        return [json_obj]
        
    # Priority 1: instruction/input/output format
    if "instruction" in json_obj and "output" in json_obj:
        prompt = create_prompt(json_obj)
        completion = json_obj["output"]
        if isinstance(completion, (dict, list)):
            completion = json.dumps(completion, indent=2, ensure_ascii=False)
        return [{"prompt": prompt, "completion": str(completion).strip()}]

    # Priority 2: question/answer format
    elif "question" in json_obj and "answer" in json_obj:
        return [{"prompt": str(json_obj["question"]).strip(), "completion": str(json_obj["answer"]).strip()}]

    # Priority 3: judul/penjelasan/kode format
    elif "judul" in json_obj and "kode" in json_obj and "penjelasan" in json_obj:
        prompt = f"{json_obj['judul']}\n\n{json_obj['penjelasan']}".strip()
        completion = str(json_obj["kode"]).strip()
        return [{"prompt": prompt, "completion": completion}]
        
    # Priority 4: UseCase/BusinessLogic/CodeSample format
    elif "UseCase" in json_obj and "BusinessLogic" in json_obj and "CodeSample" in json_obj:
        prompt = f"Use Case: {json_obj['UseCase']}\n\nBusiness Logic: {json_obj['BusinessLogic']}".strip()
        completion = json_obj["CodeSample"]
        if isinstance(completion, (dict, list)):
            completion = json.dumps(completion, indent=2, ensure_ascii=False)
        
        if "PenjelasanRelasiFitur" in json_obj:
            prompt += f"\n\n{json_obj['PenjelasanRelasiFitur']}"
        elif "Remarks" in json_obj:
            prompt += f"\n\n{json_obj['Remarks']}"

        return [{"prompt": prompt, "completion": str(completion).strip()}]

    # Priority 5: Structure format
    elif "UseCase" in json_obj and "Structure" in json_obj and isinstance(json_obj["Structure"], dict):
        prompt = f"Use Case: {json_obj['UseCase']}".strip()
        if "Description" in json_obj:
            prompt += f"\n\nDescription: {json_obj['Description']}"
        completion = json.dumps(json_obj["Structure"], indent=2, ensure_ascii=False)
        return [{"prompt": prompt, "completion": completion}]

    # Priority 6: Components format
    elif "UseCase" in json_obj and "Components" in json_obj and isinstance(json_obj["Components"], dict):
        prompt = f"Use Case: {json_obj['UseCase']}".strip()
        if "Module" in json_obj:
            prompt = f"Module: {json_obj['Module']}\n{prompt}"
        if "Description" in json_obj:
            prompt += f"\n\nDescription: {json_obj['Description']}"
        completion = json.dumps(json_obj["Components"], indent=2, ensure_ascii=False)
        return [{"prompt": prompt, "completion": completion}]

    # Priority 7: Detailed implementation format (e.g., Caching example)
    elif "UseCase" in json_obj and any(k in json_obj for k in ["CacheServiceInterface", "CacheServiceImplementation", "QueryHandler"]):
        prompt_parts = []
        if "UseCase" in json_obj: prompt_parts.append(f"Use Case: {json_obj['UseCase']}")
        if "Domain" in json_obj: prompt_parts.append(f"Domain: {json_obj['Domain']}")
        if "ProjectType" in json_obj: prompt_parts.append(f"Project Type: {json_obj['ProjectType']}")
        if "UseCache" in json_obj:
            cache_strategy = f" (Strategy: {json_obj['CacheStrategy']})" if "CacheStrategy" in json_obj else ""
            prompt_parts.append(f"Use Cache: {json_obj['UseCache']}{cache_strategy}")
        if "UseTransaction" in json_obj: prompt_parts.append(f"Use Transaction: {json_obj['UseTransaction']}")
        if "Remarks" in json_obj: prompt_parts.append(f"\nRemarks: {json_obj['Remarks']}")
        
        prompt = "\n".join(prompt_parts)

        completion_parts = []
        code_sections = ["CacheServiceInterface", "CacheServiceImplementation", "QueryHandler", "Position"]
        for section in code_sections:
            if section in json_obj and isinstance(json_obj[section], dict):
                section_data = json_obj[section]
                file_name = section_data.get("File", section)
                
                if "Code" in section_data:
                    code = section_data["Code"]
                    completion_parts.append(f"// File: {file_name}\n```csharp\n{code}\n```")
                else:
                    pretty_data = json.dumps(section_data, indent=2, ensure_ascii=False)
                    completion_parts.append(f"// Section: {file_name}\n```json\n{pretty_data}\n```")

        completion = "\n\n".join(completion_parts)
        
        if prompt and completion:
            return [{"prompt": prompt, "completion": completion}]

    # Priority 8: CommandOrQuery format
    elif "UseCase" in json_obj and "CommandOrQuery" in json_obj and isinstance(json_obj["CommandOrQuery"], dict):
        prompt_parts = []
        if "UseCase" in json_obj: prompt_parts.append(f"Use Case: {json_obj['UseCase']}")
        if "Module" in json_obj: prompt_parts.append(f"Module: {json_obj['Module']}")
        if "ProjectType" in json_obj: prompt_parts.append(f"Project Type: {json_obj['ProjectType']}")
        if "Remarks" in json_obj: prompt_parts.append(f"\nRemarks: {json_obj['Remarks']}")
        
        prompt = "\n".join(prompt_parts)
        
        completion = json.dumps(json_obj["CommandOrQuery"], indent=2, ensure_ascii=False)
        
        if prompt and completion:
            return [{"prompt": prompt, "completion": completion}]

    # Fallback: Skip unknown formats
    return []

# ======================================================================================
# Main dataset preparation logic
# ======================================================================================

def prepare_dataset(input_folder, output_dir, test_size=0.11, seed=42):
    os.makedirs(output_dir, exist_ok=True)

    all_jsonl = glob.glob(os.path.join(input_folder, "**", "*.jsonl"), recursive=True)

    # --- Primary Logic: If JSONL files exist, use direct copy-and-split ---
    if all_jsonl:
        print("ℹ️ Ditemukan file .jsonl, menggunakan mode copy-dan-split langsung.")
        all_lines = []
        for f in all_jsonl:
            try:
                with open(f, "r", encoding="utf-8") as jlf:
                    # Read all lines, keeping the newline characters
                    all_lines.extend(jlf.readlines())
            except Exception as e:
                print(f"⚠️ Gagal baca file {f}: {e}")

        # Filter out any empty or whitespace-only lines
        all_lines = [line for line in all_lines if line.strip()]

        if not all_lines:
            print("❌ Tidak ada konten yang bisa dibaca dari file .jsonl.")
            return

        # Split the lines for training and evaluation
        train_lines, eval_lines = train_test_split(all_lines, test_size=test_size, random_state=seed)

        # Save the training file
        train_path = os.path.join(output_dir, "train.jsonl")
        with open(train_path, "w", encoding="utf-8") as f:
            f.writelines(train_lines)

        # Save the evaluation file
        if eval_lines:
            eval_path = os.path.join(output_dir, "eval.jsonl")
            with open(eval_path, "w", encoding="utf-8") as f:
                f.writelines(eval_lines)

        print(f"✅ Dataset siap! train.jsonl & eval.jsonl disimpan di {output_dir}")
        print(f"Total baris: {len(all_lines)}, train: {len(train_lines)}, eval: {len(eval_lines)}")
        return

    # --- Fallback Logic: If no JSONL, process CSV/JSON as before ---
    print("ℹ️ Tidak ada file .jsonl, menggunakan logika parsing CSV/JSON.")
    all_csv = glob.glob(os.path.join(input_folder, "**", "*.csv"), recursive=True)
    all_json = glob.glob(os.path.join(input_folder, "**", "*.json"), recursive=True)

    if not all_csv and not all_json:
        raise FileNotFoundError(f"Tidak ada file CSV/JSON di {input_folder}")

    records = []
    
    # --- Recursive node processing function ---
    def process_node(node):
        if isinstance(node, dict):
            records.extend(json_to_records(node))
            for value in node.values():
                process_node(value)
        elif isinstance(node, list):
            for item in node:
                process_node(item)

    # 1️⃣ Load JSON files using the recursive approach
    for f in all_json:
        try:
            with open(f, "r", encoding="utf-8") as jf:
                data = json.load(jf)
            process_node(data)
        except Exception as e:
            print(f"⚠️ Gagal parse {f}: {e}")

    # 2️⃣ Load CSV files
    for f in all_csv:
        try:
            df = pd.read_csv(f, engine='python', on_bad_lines='skip')

            # pastikan ada kolom question & answer
            if "question" in df.columns and "answer" in df.columns:
                # drop duplicate biar pertanyaan unik
                df.drop_duplicates(subset=["question"], keep='first', inplace=True)
                # buang row kosong
                df = df.dropna(subset=["question", "answer"])

                for _, row in df.iterrows():
                    records.append({
                        "instruction": str(row["question"]).strip(),
                        "input": "",
                        "output": str(row["answer"]).strip()
                    })

        except pd.errors.EmptyDataError:
            print(f"⚠️ Skipping empty CSV file: {f}")
        except KeyError:
            print(f"⚠️ Skipping CSV {f}: missing 'question' or 'answer' column.")

            
    # 3️⃣ Deduplicate, Split, and Save (for CSV/JSON path)
    if not records:
        print("❌ Tidak ada data yang berhasil di-parse. Periksa format file mentah Anda.")
        return
        
    df = pd.DataFrame(records)
    df.drop_duplicates(subset=["instruction"], keep="first", inplace=True)
    
    if len(df) < 2:
        print(f"❌ Data yang unik tidak cukup untuk dibagi menjadi train/eval set. Ditemukan: {len(df)}.")
        return

    # Ensure eval set is not empty
    actual_test_size = min(test_size, (len(df) - 1) / len(df)) if len(df) > 1 else 0
    if actual_test_size < test_size and len(df) > 1:
        print(f"⚠️ Ukuran test set disesuaikan menjadi {actual_test_size:.2f} untuk memastikan train set tidak kosong.")

    if actual_test_size > 0:
        train_df, eval_df = train_test_split(df, test_size=actual_test_size, random_state=seed)
    else:
        train_df = df
        eval_df = pd.DataFrame()

    def save_jsonl(df, filename):
        with open(filename, "w", encoding="utf-8") as f:
            for _, row in df.iterrows():
                f.write(json.dumps(row.to_dict(), ensure_ascii=False) + "\n")

    save_jsonl(train_df, os.path.join(output_dir, "train.jsonl"))
    if not eval_df.empty:
        save_jsonl(eval_df, os.path.join(output_dir, "eval.jsonl"))

    print(f"✅ Dataset siap! train.jsonl & eval.jsonl disimpan di {output_dir}")
    print(f"Total data: {len(df)}, train: {len(train_df)}, eval: {len(eval_df)}")

if __name__ == "__main__":
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    input_folder = os.path.join(project_root, "data", "csv")
    output_dir = os.path.join(project_root, "data", "processed")
    prepare_dataset(input_folder, output_dir)
