import os
import json
import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
    DataCollatorForLanguageModeling
)
from datasets import load_dataset

# ========================
# 1. Load Configuration
# ========================
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
config_path = os.path.join(os.path.dirname(__file__), 'train_config.json')

with open(config_path, 'r') as f:
    config = json.load(f)

# ========================
# 2. Paths & Hyperparameters from Config
# ========================
BASE_MODEL = os.path.join(project_root, config["model_name_or_path"])
ADAPTER_PATH = os.path.join(project_root, "models/finetuned/lora_adapter.pt") # Consistent adapter path
DATASET_PATH = os.path.join(project_root, os.path.dirname(config["train_file"])) # Get dir from train_file path
OUTPUT_DIR = os.path.join(project_root, config["output_dir"])
NUM_EPOCHS = config["num_train_epochs"]
BATCH_SIZE = config["train_batch_size"]
GRAD_ACCUM = config["gradient_accumulation_steps"]
LEARNING_RATE = config["learning_rate"]
FP16 = config["fp16"]

# ========================
# 3. Load tokenizer dan model
# ========================
print("Loading tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, use_fast=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

print("Loading model...")
model = AutoModelForCausalLM.from_pretrained(
    BASE_MODEL,
    device_map="auto",
    dtype=torch.float16 if FP16 else torch.float32
)

# ========================
# 4. Load LoRA adapter jika ada
# ========================
if os.path.exists(ADAPTER_PATH):
    print(f"Loading existing LoRA adapter from {ADAPTER_PATH}...")
    adapter_state = torch.load(ADAPTER_PATH, map_location="cpu")
    model.load_state_dict(adapter_state, strict=False)
else:
    print("No existing adapter found. Starting fresh fine-tuning...")

# ========================
# 5. Load dataset
# ========================
dataset = load_dataset("json", data_files={
    "train": os.path.join(DATASET_PATH, "train.jsonl"),
    "eval": os.path.join(DATASET_PATH, "eval.jsonl")
})

# Tokenisasi
def tokenize_function(examples):
    # Asumsikan format prompt dan completion ada di dataset
    # Jika tidak, perlu disesuaikan dengan format di dataset_prep.py
    text = [p + c for p, c in zip(examples["prompt"], examples["completion"])]
    return tokenizer(
        text,
        padding="max_length",
        truncation=True,
        max_length=512
    )

tokenized_datasets = dataset.map(tokenize_function, batched=True, remove_columns=dataset["train"].column_names)

data_collator = DataCollatorForLanguageModeling(
    tokenizer=tokenizer,
    mlm=False
)

# ========================
# 6. Training args
# ========================
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    overwrite_output_dir=True,
    num_train_epochs=NUM_EPOCHS,
    per_device_train_batch_size=BATCH_SIZE,
    per_device_eval_batch_size=BATCH_SIZE,
    gradient_accumulation_steps=GRAD_ACCUM,
    learning_rate=LEARNING_RATE,
    fp16=FP16,
    evaluation_strategy="steps",
    save_strategy="steps",
    save_steps=config["save_steps"],
    eval_steps=config["save_steps"], # samakan dengan save_steps
    logging_steps=config["logging_steps"],
    report_to="none"
)

# ========================
# 7. Trainer
# ========================
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_datasets["train"],
    eval_dataset=tokenized_datasets["eval"],
    tokenizer=tokenizer,
    data_collator=data_collator
)

# ========================
# 8. Fine-tune
# ========================
print("Starting real-time fine-tuning...")
trainer.train()

# ========================
# 9. Save LoRA adapter
# ========================
os.makedirs(OUTPUT_DIR, exist_ok=True)
adapter_save_path = os.path.join(OUTPUT_DIR, "lora_adapter.pt")
print(f"Saving LoRA adapter to {adapter_save_path}...")

# Ekstrak dan simpan hanya state dict dari adapter (jika menggunakan PEFT)
# Jika tidak, ini akan menyimpan seluruh model
# Untuk konsistensi, sebaiknya gunakan PEFT seperti di trainer.py
# Namun, untuk menjaga logika skrip ini, kita simpan seluruh state_dict
# Perlu diingat ini BUKAN LoRA adapter murni jika PEFT tidak dipakai
model_state_dict = {k: v for k, v in model.state_dict().items() if "lora" in k}
if not model_state_dict:
    print("Warning: No LoRA layers found. Saving the entire model state.")
    torch.save(model.state_dict(), adapter_save_path)
else:
    torch.save(model_state_dict, adapter_save_path)

print("Fine-tuning complete!")
