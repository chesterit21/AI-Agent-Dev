
import json
import os

# ======================================================================================
# Functions copied from dataset_prep.py for isolated testing
# ======================================================================================

def create_prompt(record):
    """
    Creates a structured prompt from the instruction-input-output format.
    """
    instruction = record.get("instruction", "")
    inp = record.get("input", "")
    
    # Handle title separately if it exists
    title = record.get("title", "")
    if title:
        instruction = f"{title}\n\n{instruction}"

    if inp:
        return f"### Instruction:\n{instruction.strip()}\n\n### Input:\n{inp.strip()}\n\n### Response:"
    return f"### Instruction:\n{instruction.strip()}\n\n### Response:"

def json_to_records(json_obj):
    """
    Converts various JSON formats to the standard {prompt, completion} format.
    This is the function to be improved.
    """
    if not isinstance(json_obj, dict):
        return []

    # Priority 1: instruction/input/output format (also checks for title)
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

    # Fallback: Skip unknown formats
    return []

# ======================================================================================
# Main debug logic
# ======================================================================================

def debug_file_parser(file_path):
    """
    Parses a single JSON file using a recursive approach and prints the count of found records.
    """
    records = []

    def process_node(node):
        """Recursively traverses the JSON structure."""
        if isinstance(node, dict):
            # First, try to parse the dictionary itself as a potential record
            records.extend(json_to_records(node))
            
            # Then, recursively process the values of the dictionary
            for value in node.values():
                process_node(value)
                
        elif isinstance(node, list):
            # If the node is a list, iterate through its items
            for item in node:
                process_node(item)

    print(f"--- Menganalisis file: {os.path.basename(file_path)} ---")
    try:
        with open(file_path, "r", encoding="utf-8") as jf:
            data = json.load(jf)
        
        process_node(data)
        
        # Deduplicate records based on the prompt
        unique_prompts = set()
        unique_records = []
        for record in records:
            prompt = record.get("prompt")
            if prompt and prompt not in unique_prompts:
                unique_prompts.add(prompt)
                unique_records.append(record)
        
        print(f"✅ Analisis selesai.")
        print(f"Total data unik yang ditemukan: {len(unique_records)}\n")
        return len(unique_records)

    except Exception as e:
        print(f"⚠️ Gagal mem-parsing file: {e}\n")
        return 0

if __name__ == "__main__":
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # List of files to debug
    files_to_debug = [
        "data/raw/deeplearning/dataset_domain_driven_design_.json",
        "data/raw/deeplearning/dataset_di.json",
        "data/raw/deeplearning/dataset_dotnet_general_v2.json",
        "data/raw/deeplearning/dataset_dotnet_general.json"
    ]
    
    total_found = 0
    for file_rel_path in files_to_debug:
        file_abs_path = os.path.join(project_root, file_rel_path)
        if os.path.exists(file_abs_path):
            total_found += debug_file_parser(file_abs_path)
        else:
            print(f"❓ File tidak ditemukan: {file_abs_path}\n")

    print("="*40)
    print(f"TOTAL DATA UNIK DARI SEMUA FILE: {total_found}")
    print("="*40)
