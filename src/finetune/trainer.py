# src/finetune/trainer.py
import os
import json
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, Trainer, TrainingArguments, DataCollatorForLanguageModeling
from datasets import load_dataset
from peft import LoraConfig, get_peft_model

# -------------------------------
# 1️⃣ Load Configuration
# -------------------------------
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
config_path = os.path.join(os.path.dirname(__file__), 'train_config.json')

with open(config_path, 'r') as f:
    config = json.load(f)

# -------------------------------
# 2️⃣ Paths & Hyperparameters from Config
# -------------------------------
model_name_or_path = os.path.join(project_root, config["model_name_or_path"])
train_file = os.path.join(project_root, config["train_file"])
eval_file = os.path.join(project_root, config["eval_file"])
output_dir = os.path.join(project_root, config["output_dir"])

num_train_epochs = config["num_train_epochs"]
train_batch_size = config["train_batch_size"]
eval_batch_size = config["eval_batch_size"]
learning_rate = config["learning_rate"]
warmup_steps = config["warmup_steps"]
save_steps = config["save_steps"]
logging_steps = config["logging_steps"]
gradient_accumulation_steps = config["gradient_accumulation_steps"]
fp16 = config["fp16"]
lora_r = config["lora_r"]
lora_alpha = config["lora_alpha"]
lora_dropout = config["lora_dropout"]

# -------------------------------
# 3️⃣ Load tokenizer
# -------------------------------
print("Loading tokenizer...")
print(f"Model path: {model_name_or_path}")
tokenizer = AutoTokenizer.from_pretrained(model_name_or_path)
tokenizer.pad_token = tokenizer.eos_token  # prevent padding issues

# -------------------------------
# 4️⃣ Load dataset
# -------------------------------
print("Loading datasets...")
dataset = load_dataset("json", data_files={"train": train_file, "eval": eval_file})

# -------------------------------
# 4.5️⃣ Tokenize dataset
# -------------------------------
def tokenize_function(examples):
    # Simple concatenation of prompt and completion, you might want to format this differently
    text = [p + c for p, c in zip(examples["prompt"], examples["completion"])]
    return tokenizer(text, truncation=True, padding="max_length", max_length=512)

tokenized_datasets = dataset.map(tokenize_function, batched=True, remove_columns=["prompt", "completion"])

# -------------------------------
# 5️⃣ Load base model
# -------------------------------
print("Loading model...")
model = AutoModelForCausalLM.from_pretrained(
    model_name_or_path,
    device_map="auto",
    torch_dtype=torch.float16,  # use fp16
    load_in_8bit=True  # jika mau 8bit untuk menghemat VRAM
)

# -------------------------------
# 6️⃣ Prepare model for LoRA
# -------------------------------
lora_config = LoraConfig(
    r=lora_r,
    lora_alpha=lora_alpha,
    target_modules=["q_proj", "v_proj"],
    lora_dropout=lora_dropout,
    bias="none",
    task_type="CAUSAL_LM"
)
model = get_peft_model(model, lora_config)

# -------------------------------
# 7️⃣ Data collator
# -------------------------------
data_collator = DataCollatorForLanguageModeling(tokenizer, mlm=False)

# -------------------------------
# 8️⃣ Training arguments
# -------------------------------
training_args = TrainingArguments(
    output_dir=output_dir,
    num_train_epochs=num_train_epochs,
    per_device_train_batch_size=train_batch_size,
    per_device_eval_batch_size=eval_batch_size,
    gradient_accumulation_steps=gradient_accumulation_steps,
    eval_strategy="steps",
    save_strategy="steps",
    logging_strategy="steps",
    eval_steps=save_steps,
    save_steps=save_steps,
    logging_steps=logging_steps,
    learning_rate=learning_rate,
    warmup_steps=warmup_steps,
    fp16=fp16,
    save_total_limit=3,
    load_best_model_at_end=True,
    report_to="none",  # kalau mau integrasi dengan WandB bisa diganti
)

# -------------------------------
# 9️⃣ Trainer
# -------------------------------
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_datasets["train"],
    eval_dataset=tokenized_datasets["eval"],
    tokenizer=tokenizer,
    data_collator=data_collator,
)

# -------------------------------
# 1️⃣0️⃣ Start training
# -------------------------------
print("Start fine-tuning...")
trainer.train()

# -------------------------------
# 1️⃣1️⃣ Save final model
# -------------------------------
print(f"Saving model to {output_dir}")
model.save_pretrained(output_dir)
tokenizer.save_pretrained(output_dir)
print("Fine-tuning finished!")
