import os
import json
import torch
from pathlib import Path
from datasets import load_dataset, interleave_datasets, DatasetDict
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    Trainer,
    TrainingArguments,
    DataCollatorForLanguageModeling,
    BitsAndBytesConfig,
    EarlyStoppingCallback
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

# ==============================================================
# 1️⃣ Load config
# ==============================================================
project_root = Path(__file__).resolve().parents[2]  # adjust to your repo
config_path = Path(__file__).resolve().parent / "train_config.json"

with open(config_path, "r", encoding="utf-8") as f:
    config = json.load(f)

model_name_or_path = str(project_root / config["model_name_or_path"])
train_files = config.get("train_files", [])
eval_files = config.get("eval_files", [])
output_dir = str(project_root / config["output_dir"])

# ==============================================================
# 2️⃣ Tokenizer
# ==============================================================
print("Loading tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(model_name_or_path, trust_remote_code=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "left"

# ==============================================================
# 3️⃣ Normalize different dataset formats
# ==============================================================
import json

# ==============================================================
#  Puncak Mahakarya: Fungsi Normalisasi Universal
# Versi ini telah di-refactor untuk memetakan dataset
# Pola-Pedia, Latihan-Set, Log-Analisis, dan Narasi-Set
# ke dalam format training QLoRA.
# ==============================================================
def normalize_example(ex, tokenizer=None):
    """
    Mengubah berbagai format contoh dataset menjadi format input/output standar
    untuk fine-tuning berbasis instruksi.
    
    Mendukung format standar (WizardCoder, Chat, dll.) dan format kustom:
    - Pola-Pedia: Mengajarkan teori dan konsep setiap pola.
    - Latihan-Set: Mengajarkan aplikasi pola pada soal terkurasi.
    - Log-Analisis: Mengajarkan analisis post-mortem dan meta-kognitif.
    - Narasi-Set: Mengajarkan sintesis dan komunikasi naratif.
    """
    
    # --------------------------------------------------------------------------
    # 1. Penanganan Dataset Mahakarya (Pemeriksaan Paling Spesifik Dahulu)
    # --------------------------------------------------------------------------

    # Format 1: Pola-Pedia (Mengajarkan TEORI)
    # Diidentifikasi dengan adanya 'kode_pola' dan 'cara_kerja'.
    if "kode_pola" in ex and "cara_kerja" in ex:
        
        # Helper to format list of parameter objects
        def format_params(params):
            if not isinstance(params, list):
                return "Tidak ada parameter."
            return "\n".join([f"- **{p.get('nama', 'N/A')}** (`{p.get('tipe', 'N/A')}`): {p.get('deskripsi', 'N/A')}" for p in params])

        instruction = f"Jelaskan secara komprehensif tentang pola {ex.get('kode_pola', 'N/A')}: {ex.get('nama_pola', 'N/A')}."
        
        # Input is the raw data from the use case to train application.
        input_data = json.dumps(ex.get('studi_kasus_latihan', {}).get('data_input_ringkas', {}), indent=2, ensure_ascii=False)
        
        # Output is the ideal structured answer, synthesizing all knowledge.
        output_cara_kerja = "\n".join([f"  {i+1}. {langkah}" for i, langkah in enumerate(ex.get('cara_kerja', []))])
        
        # Safely access nested properties
        konteks = ex.get('konteks_performa', {})
        output_konteks = "\n".join([f"- {kondisi}" for kondisi in konteks.get('kondisi_ideal_penggunaan', [])])
        output_kelemahan = "\n".join([f"- {lemah}" for lemah in konteks.get('potensi_kelemahan', [])])
        
        relasi = ex.get('relasi_pola', {})
        pola_terkait = relasi.get('pola_terkait', [])
        pola_konflik = relasi.get('pola_konflik', [])
        output_terkait = ", ".join(pola_terkait) if pola_terkait else "Tidak ada"
        output_konflik = ", ".join(pola_konflik) if pola_konflik else "Tidak ada"

        param_input_str = format_params(ex.get('parameter_input'))
        format_output_obj = ex.get('format_output', {})
        format_output_str = f"**Tipe:** `{format_output_obj.get('tipe', 'N/A')}`\n**Deskripsi:** {format_output_obj.get('deskripsi', 'N/A')}"

        kasus = ex.get('studi_kasus_latihan', {})
        
        output = f"""
### **Ringkasan**
{ex.get('deskripsi_singkat', 'N/A')}
**Tipe Pola:** {ex.get('tipe_pola', 'N/A')}

### **Parameter Input**
{param_input_str}

### **Format Output**
{format_output_str}

### **Cara Kerja**
{output_cara_kerja}

### **Konteks & Performa**
- **Tingkat Kepercayaan:** {konteks.get('tingkat_kepercayaan', 'N/A')}
- **Kompleksitas:** {konteks.get('kompleksitas', 'N/A')}
- **Kondisi Ideal:**\n{output_konteks}
- **Potensi Kelemahan:**\n{output_kelemahan}

### **Relasi Pola**
- **Terkait:** {output_terkait}
- **Konflik:** {output_konflik}

### **Analisis Studi Kasus**
**Deskripsi Kasus:** {kasus.get('deskripsi_kasus', 'N/A')}
**Instruksi Latihan:** {kasus.get('instruksi_latihan_untuk_ai', 'N/A')}
**Output yang Diharapkan:** {kasus.get('output_yang_diharapkan', 'N/A')}

**Interpretasi Hasil:**
Berdasarkan data input yang diberikan, berikut adalah interpretasinya:
{kasus.get('interpretasi_hasil', 'N/A')}
"""
        return {"input": f"### Instruction:\n{instruction}\n\n### Input:\n{input_data}", "output": output.strip()}

    # Format 2: Latihan-Set (Mengajarkan PRAKTIK)
    # Diidentifikasi dengan adanya 'latihan_id'.
    elif "latihan_id" in ex:
        instruction = f"Selesaikan latihan '{ex['latihan_id']}' untuk menguji pemahaman pola '{ex['kode_pola_target']}'.\nTujuan: {ex.get('tujuan_pembelajaran', '')}"
        input_data = json.dumps(ex['konteks_latihan']['data_historis'], indent=2)
        
        output_langkah = "\n".join([f"  {i+1}. {langkah}" for i, langkah in enumerate(ex['jawaban_benar']['langkah_penyelesaian'])])
        output = f"""
### **Hasil yang Diharapkan**
{json.dumps(ex['jawaban_benar']['output'])}

### **Langkah Penyelesaian**
{output_langkah}
"""
        return {"input": f"### Instruction:\n{instruction}\n\n### Task:\n{ex['tugas']}\n\n### Input Data:\n{input_data}", "output": output.strip()}
    
    # Format 3: Log-Analisis (Mengajarkan REFLEKSI)
    # Diidentifikasi dengan adanya 'analisis_id'.
    elif "analisis_id" in ex:
        instruction = ex['instruction']
        input_data = json.dumps(ex['konteks'], indent=2)

        pola_relevan = "\n".join([f"- **{p['kode_pola']}**: {p['kontribusi']}" for p in ex['proses_analisis_rollback']['pola_relevan']])
        pola_tidak_relevan = "\n".join([f"- **{p['kode_pola']}**: {p['alasan']}" for p in ex['proses_analisis_rollback']['pola_tidak_relevan']])
        
        output = f"""
### **Hasil Analisis Rollback**
**Pola yang Terbukti Relevan:**
{pola_relevan}

**Pola yang Terbukti Tidak Relevan:**
{pola_tidak_relevan}

### **Ringkasan & Tugas Meta-Analisis**
**Ringkasan:** {ex['ringkasan_dan_tugas_meta']['ringkasan_performa_pola']}
**Tugas Lanjutan untuk AI:** {ex['ringkasan_dan_tugas_meta']['tugas_analisis_untuk_ai']}
"""
        return {"input": f"### Instruction:\n{instruction}\n\n### Konteks Analisis:\n{input_data}", "output": output.strip()}

    # Format 4: Narasi-Set (Mengajarkan KOMUNIKASI)
    # Diidentifikasi dengan adanya 'narasi_id'.
    elif "narasi_id" in ex:
        user_request = ex['konteks_awal']['permintaan_user']
        internal_summary = json.dumps(ex['proses_analisis_internal_ringkas'], indent=2)
        
        narasi = ex['output_narasi_ai']
        hasil_utama_formatted = "\n".join([f"- **{h['posisi']}**: {', '.join(h['hasil'])} ({h['catatan_kunci']})" for h in narasi['hasil_utama']])

        output = f"""
{narasi['salam_pembuka']}

### **Ringkasan Eksekutif**
{narasi['ringkasan_eksekutif']}

### **Hasil Utama Eliminasi**
{hasil_utama_formatted}

### **Highlight Analisis**
{narasi['highlight_analisis']}

### **Potensi Risiko & Keraguan**
{narasi['potensi_risiko_dan_keraguan']}

### **Saran Interaksi Lanjutan**
{narasi['saran_interaksi_lanjutan']}
"""
        return {"input": f"### User Request:\n{user_request}\n\n### Internal Analysis Summary:\n{internal_summary}", "output": output.strip()}
   
    # Jika tidak ada format yang cocok
    return {"input": "", "output": ""}
# ==============================================================
# 4️⃣ Load datasets (multi-file)
# ==============================================================
def load_and_normalize(files):
    datasets = []
    for f in files:
        abs_path = project_root / f
        if not abs_path.exists():
            print(f"[WARN] Dataset missing: {abs_path}")
            continue
        ds = load_dataset("json", data_files=str(abs_path), split="train")
        ds = ds.map(normalize_example)
        datasets.append(ds)
        print(f"[OK] Loaded {len(ds)} samples from {f}")
    return datasets

train_datasets = load_and_normalize(train_files)
eval_datasets = load_and_normalize(eval_files)

# interleave training sets (balance or weighted)
weights = config.get("train_weights", [1.0 / len(train_datasets)] * len(train_datasets))
train_dataset = (
    interleave_datasets(train_datasets, probabilities=weights, seed=42)
    if len(train_datasets) > 1
    else train_datasets[0]
)

eval_dataset = None
if eval_datasets:
    eval_dataset = interleave_datasets(eval_datasets, seed=123) if len(eval_datasets) > 1 else eval_datasets[0]

dataset_dict = {"train": train_dataset}
if eval_dataset:
    dataset_dict["eval"] = eval_dataset
dataset = DatasetDict(dataset_dict)

print(f"Train size: {len(dataset['train'])}" + (f" | Eval size: {len(dataset['eval'])}" if 'eval' in dataset else ""))

# ==============================================================
# 5️⃣ Tokenization
# ==============================================================
def tokenize_function(batch):
    texts = [f"{i}\n\n### Response:\n{o}" for i, o in zip(batch["input"], batch["output"])]
    return tokenizer(texts, truncation=True, padding="max_length", max_length=config["max_seq_length"])

tokenized_datasets = dataset.map(tokenize_function, batched=True, remove_columns=list(dataset["train"].features))

# ==============================================================
# 6️⃣ Load model with QLoRA
# ==============================================================
print(f"Loading model: {model_name_or_path} with {config['bits']}-bit quantization...")
quant_cfg = None
if config["bits"] == 4:
    quant_cfg = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
    )
elif config["bits"] == 8:
    quant_cfg = BitsAndBytesConfig(load_in_8bit=True)

model = AutoModelForCausalLM.from_pretrained(
    model_name_or_path,
    device_map="auto",
    quantization_config=quant_cfg,
    trust_remote_code=True,
)

# ==============================================================
# 7️⃣ LoRA Config
# ==============================================================
model = prepare_model_for_kbit_training(model)
lora_config = LoraConfig(
    r=config["lora_r"],
    lora_alpha=config["lora_alpha"],
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj","up_proj","down_proj","gate_proj"],
    lora_dropout=config["lora_dropout"],
    bias="none",
    task_type="CAUSAL_LM",
)
model = get_peft_model(model, lora_config)

# ==============================================================
# 8️⃣ Trainer setup
# ==============================================================
data_collator = DataCollatorForLanguageModeling(tokenizer, mlm=False)

training_args = TrainingArguments(
    output_dir=output_dir,
    max_steps=config["max_steps"],
    per_device_train_batch_size=config["train_batch_size"],
    per_device_eval_batch_size=config["eval_batch_size"],
    gradient_accumulation_steps=config["gradient_accumulation_steps"],
    eval_strategy="steps",
    eval_steps=config["save_steps"],
    save_strategy="steps",
    save_steps=config["save_steps"],
    logging_steps=config["logging_steps"],
    learning_rate=config["learning_rate"],
    lr_scheduler_type="cosine",
    warmup_steps=config["warmup_steps"],
    optim="adamw_torch",
    fp16=config["fp16"],
    save_total_limit=3,
    load_best_model_at_end=True,
    report_to="none",
    max_grad_norm=1.0,
    weight_decay=0.1,
    label_smoothing_factor=0.1,
    gradient_checkpointing=True,
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_datasets["train"],
    eval_dataset=tokenized_datasets.get("eval"),
    tokenizer=tokenizer,
    data_collator=data_collator,
)

trainer.add_callback(EarlyStoppingCallback(
    early_stopping_patience=5,
    early_stopping_threshold=0.0
))

# ==============================================================
# 9️⃣ Train & Save
# ==============================================================
print("🚀 Starting QLoRA fine-tuning...")
trainer.train()

print(f"💾 Saving trained model to {output_dir}")
model.save_pretrained(output_dir)
tokenizer.save_pretrained(output_dir)
print("✅ Training finished successfully!")
