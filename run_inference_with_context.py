import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
import os
import glob

# ======================================================================================
# Konfigurasi
# ======================================================================================

# 1. Atur path ke model fine-tuned Anda
MODEL_PATH = "models/finetuned/SFCore-QC0.5B-it-ID"

# 2. Atur path ke folder yang ingin dijadikan konteks. 
#    Skrip akan membaca SEMUA file di dalam folder ini dan subfoldernya.
#    Ubah path ini sesuai dengan direktori yang relevan untuk pertanyaan Anda.
CONTEXT_FOLDER_PATH = "src/"

# 3. Tulis pertanyaan Anda di sini
USER_QUESTION = "Bro, terus kenapa Domain Model gak pakai struct dan record."

# ======================================================================================
# Fungsi untuk Membaca Konteks File
# ======================================================================================

def read_all_files_in_folder(folder_path):
    """
    Membaca semua file teks dari sebuah folder dan subfoldernya,
    menggabungkan isinya menjadi satu string konteks.
    """
    print(f"Membaca semua file dari direktori: {folder_path}")
    all_content = []
    
    # Menggunakan glob untuk mencari semua file secara rekursif
    for filepath in glob.glob(os.path.join(folder_path, '**', '*'), recursive=True):
        if os.path.isfile(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    file_content = f.read()
                    all_content.append(f"--- Path File: {filepath} ---")
                    all_content.append(file_content)
                    all_content.append(f"\n--- Akhir File: {filepath} ---\n\n")
            except Exception as e:
                print(f"⚠️ Gagal membaca file {filepath}: {e}")
                
    if not all_content:
        print("⚠️ Tidak ada file yang berhasil dibaca dari folder konteks.")
        return "Tidak ada konteks file yang diberikan."
        
    return "".join(all_content)

# ======================================================================================
# Skrip Utama
# ======================================================================================

# 1️⃣ Muat tokenizer dan model
print(f"Memuat model dari: {MODEL_PATH}")
try:
    tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_PATH,
        device_map="cuda",
        dtype=torch.float16,
        trust_remote_code=True
    )
except Exception as e:
    print(f"❌ Gagal memuat model atau tokenizer. Pastikan path '{MODEL_PATH}' sudah benar. Error: {e}")
    exit()

# 2️⃣ Baca konteks dari file dan buat prompt
file_context = read_all_files_in_folder(CONTEXT_FOLDER_PATH)

prompt = f"""Kamu adalah asisten AI AHLI dalam pemrograman C#, asp.netcore dan .NET Ekosistem Serta web Front End Modern Seperti Vue.js, React.js dan nodejs. 
Aturan:
- Jawablah hanya dalam bahasa Indonesia.
- Jangan gunakan bahasa Inggris sama sekali.
- Jika ada code, berikan komentar dalam bahasa Indonesia.

Berikut adalah konteks dari beberapa file yang relevan untuk membantumu menjawab:
================================
KONTEKS FILE:
{file_context}
================================

Berdasarkan konteks di atas, jawab pertanyaan berikut.

Pertanyaan: {USER_QUESTION}
Jawaban:
"""

print("\nMembuat prompt dan mengirim ke model...")
inputs = tokenizer(prompt, return_tensors="pt").to("cuda")

# 3️⃣ Generate jawaban
with torch.no_grad():
    output_ids = model.generate(
        **inputs,
        max_new_tokens=2048,
        temperature=0.9,
        top_p=0.75,
        do_sample=True,
        repetition_penalty=1.1
    )

# 4️⃣ Decode dan cetak hasil
output_text = tokenizer.decode(output_ids[0], skip_special_tokens=True)
final_answer = output_text.split("Jawaban:")[-1].strip()

print("\nJawaban Model:\n" + '-'*20)
print(final_answer)
