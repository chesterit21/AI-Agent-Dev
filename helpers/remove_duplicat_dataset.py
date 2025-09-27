import json
import os

# Schemas for dataset validation
SCHEMAS = {
    "instruction.jsonl": {"instruction", "input", "output"},
    "chat.jsonl": {"messages"},
    "completion.jsonl": {"text"},
    "wizardcoder.jsonl": {"instruction", "input", "reasoning", "code", "output"},
    "evolinstruct.jsonl": {"instruction", "input", "initial_code", "revised_code", "revised_output", "reasoning"},
}

def get_key_instruction(data):
    """Mengekstrak kunci dari properti 'instruction'."""
    return data.get('instruction')

def get_key_chat(data):
    """Mengekstrak kunci dari pesan dengan role 'user'."""
    if 'messages' in data and isinstance(data['messages'], list):
        for message in data['messages']:
            if isinstance(message, dict) and message.get('role') == 'user':
                return message.get('content')
    return None

def get_key_completion(data):
    """Mengekstrak kunci dari properti 'text'."""
    return data.get('text')

def validate_chat_messages(data):
    """Validates the structure of messages in chat.jsonl data."""
    if "messages" not in data or not isinstance(data["messages"], list):
        return False
    
    # Clean up extra properties in messages and validate structure
    valid_messages = []
    for message in data["messages"]:
        if isinstance(message, dict) and "role" in message and "content" in message:
            # Keep only 'role' and 'content'
            cleaned_message = {"role": message["role"], "content": message["content"]}
            valid_messages.append(cleaned_message)
    
    data["messages"] = valid_messages
    
    # Check if there is at least a user and assistant message after cleaning.
    roles = {msg.get("role") for msg in data["messages"]}
    return "user" in roles and "assistant" in roles

def clean_and_validate_data(data, filename):
    """Cleans and validates a data object based on the schema for the given filename."""
    schema_keys = SCHEMAS.get(filename)
    if not schema_keys:
        return data  # No schema for this file, return as is.

    # Logic 1: Remove properties not in schema
    data_keys = set(data.keys())
    extra_keys = data_keys - schema_keys
    for key in extra_keys:
        del data[key]

    # Logic 2: Check for missing required properties
    missing_keys = schema_keys - set(data.keys())
    if missing_keys:
        return None  # Signal to remove row

    # Special validation for chat.jsonl
    if filename == "chat.jsonl":
        if not validate_chat_messages(data):
            return None  # Signal to remove row

    return data

def deduplicate_jsonl(file_path, key_extractor):
    """Menghapus duplikat dari file JSONL dan memvalidasi strukturnya."""
    if not os.path.exists(file_path):
        print(f"Peringatan: File tidak ditemukan di {file_path}, dilewati.")
        return

    filename = os.path.basename(file_path)
    seen_keys = set()
    unique_lines = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        for line in lines:
            try:
                data = json.loads(line)
                
                # Clean and validate data
                cleaned_data = clean_and_validate_data(data, filename)

                if cleaned_data is None:
                    # Row is invalid, skip it
                    continue
                
                data = cleaned_data
                key = key_extractor(data)
                
                # Hanya proses jika kunci valid dan belum pernah dilihat
                if key and key not in seen_keys:
                    seen_keys.add(key)
                    unique_lines.append(json.dumps(data, ensure_ascii=False) + '\n')
            except (json.JSONDecodeError, TypeError):
                print(f"Peringatan: Melewati baris yang salah format di {filename}: {line.strip()}")

        # Menulis kembali data unik ke file asli
        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(unique_lines)
            
        print(f"Proses selesai untuk {filename}. Menemukan dan menyimpan {len(unique_lines)} baris unik.")

    except Exception as e:
        print(f"Terjadi kesalahan saat memproses file {file_path}: {e}")

def main():
    """Fungsi utama untuk menjalankan proses deduplikasi."""
    base_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'processed')
    
    files_to_process = {
        "instruction.jsonl": get_key_instruction,
        "chat.jsonl": get_key_chat,
        "completion.jsonl": get_key_completion,
        "wizardcoder.jsonl": get_key_instruction,
        "evolinstruct.jsonl": get_key_instruction
    }
    
    print("Memulai proses penghapusan data duplikat dan validasi format di direktori data/processed/...")
    
    for filename, key_func in files_to_process.items():
        file_path = os.path.join(base_dir, filename)
        deduplicate_jsonl(file_path, key_func)
        
    print("\nProses deduplikasi dan validasi selesai.")

if __name__ == "__main__":
    main()