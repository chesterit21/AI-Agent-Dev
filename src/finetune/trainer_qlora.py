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
def normalize_example(ex):
    # WizardCoder style
    if "instruction" in ex and "code" in ex:
        return {
            "input": f"### Instruction:\n{ex['instruction']}\n\n### Input:\n{ex.get('input','')}",
            "output": ex.get("reasoning","") + "\n" + ex.get("code","") + "\n" + ex.get("output",""),
        }
    # Evol-Instruct
    if "initial_code" in ex and "revised_code" in ex:
        return {
            "input": f"### Instruction:\n{ex.get('instruction','')}\n\n### Initial Code:\n{ex.get('initial_code','')}\n\n### Initial Output:\n{ex.get('initial_output','')}",
            "output": ex.get("revised_code","") + "\n" + ex.get("revised_output",""),
        }
    # Chat format
    if "messages" in ex:
        try:
            chat_text = tokenizer.apply_chat_template(ex["messages"], tokenize=False, add_generation_prompt=False)
            return {"input": chat_text, "output": ""}
        except Exception:
            parts = [f"{m['role'].upper()}: {m['content']}" for m in ex["messages"]]
            return {"input": "\n".join(parts), "output": ""}
    # Completion-only
    if "text" in ex:
        return {"input": "", "output": ex["text"]}
    # Instruction-only
    if "instruction" in ex and "output" in ex:
        return {
            "input": f"### Instruction:\n{ex['instruction']}\n\n### Input:\n{ex.get('input','')}",
            "output": ex["output"],
        }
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
    deepspeed="src/finetune/ds_config.json",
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
    fp16=config["fp16"],
    save_total_limit=3,
    load_best_model_at_end=True,
    report_to="none",
    max_grad_norm = 1.0,
    weight_decay=0.1,
    label_smoothing_factor=0.1,
    gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},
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
    early_stopping_patience=3,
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
