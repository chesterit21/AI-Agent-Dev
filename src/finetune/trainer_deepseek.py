#!/usr/bin/env python3
"""
Optimized Fine-tuning Script for DeepSeek Coder as Agent AI Developer
Best Practices Implementation for RTX 4060 8GB
"""

import os
import json
import torch
from pathlib import Path
from datasets import load_dataset, interleave_datasets, DatasetDict, concatenate_datasets
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    Trainer,
    TrainingArguments,
    DataCollatorForLanguageModeling,
    BitsAndBytesConfig,
    EarlyStoppingCallback,
    set_seed
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
import logging

# ==============================================================
# 🛠️ SETUP & CONFIGURATION
# ==============================================================

# Set seed for reproducibility
set_seed(42)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load config
project_root = Path(__file__).resolve().parents[2]
config_path = Path(__file__).resolve().parent / "train_config.json"

with open(config_path, "r", encoding="utf-8") as f:
    config = json.load(f)

model_name_or_path = str(project_root / config["model_name_or_path"])
output_dir = str(project_root / config["output_dir"])
os.makedirs(output_dir, exist_ok=True)

# ==============================================================
# 🔤 TOKENIZER OPTIMIZATION
# ==============================================================

print("🚀 Loading and optimizing tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(
    model_name_or_path,
    trust_remote_code=True,
    use_fast=True,  # Critical for performance
    padding_side="left",  # Essential for causal LM
    truncation_side="left"
)

# Ensure tokenizer has proper tokens
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token
if tokenizer.sep_token is None:
    tokenizer.sep_token = "<|sep|>"

# Add special tokens for Agent AI capabilities
agent_special_tokens = [
    '<file_read>', '<file_write>', '<code_refactor>', '<db_query>',
    '<cli_execute>', '<vscode_integration>', '<step>', '<action>', '<result>',
    '<think>', '<execute>', '<observation>', '[C#]', '[ASP.NET]', '[JavaScript]'
]

tokenizer.add_tokens(agent_special_tokens, special_tokens=True)
print(f"✅ Added {len(agent_special_tokens)} special tokens for Agent AI")

# ==============================================================
# 📊 DATASET PROCESSING OPTIMIZATION
# ==============================================================

def normalize_example(ex):
    """Optimized normalization for Agent AI datasets"""
    
    # Agent AI specific format - UPDATED VERSION
    if "agent_task" in ex:
        # Build context information
        context_info = ""
        if ex.get("context"):
            context_info = f"\n\n### Context:\n{ex['context']}"
        if ex.get("programming_language"):
            context_info += f"\n### Programming Language: {ex['programming_language']}"
        if ex.get("difficulty"):
            context_info += f"\n### Difficulty: {ex['difficulty']}"
        
        # Construct the full prompt
        input_text = f"### Task:\n{ex['agent_task']}{context_info}\n\n### Thought Process:\n<think>{ex.get('reasoning', '')}</think>\n<execute>"
        
        # Build output with action and result
        output_text = f"{ex.get('action', '')}</execute>"
        if ex.get("result"):
            output_text += f"\n<observation>{ex['result']}</observation>"
        
        return {"input": input_text, "output": output_text}
    
        # Enhanced instruction format for Agent AI
    if "instruction" in ex and any(keyword in ex.get("instruction", "").lower() for keyword in ["file", "create", "refactor", "database", "cli"]):
        input_text = f"### Task:\n{ex['instruction']}\n\n### Context:\n{ex.get('context', '')}"
        return {"input": input_text, "output": ex["output"]}
    
    # WizardCoder style
    if "instruction" in ex and "output" in ex:
        return {
            "input": f"### Instruction:\n{ex['instruction']}\n\n### Input:\n{ex.get('input', '')}",
            "output": ex["output"],
        }
    
    # Chat format with template
    if "messages" in ex:
        try:
            # Use chat template if available
            chat_text = tokenizer.apply_chat_template(
                ex["messages"], 
                tokenize=False, 
                add_generation_prompt=False
            )
            return {"input": chat_text, "output": ""}
        except Exception:
            # Fallback manual formatting
            parts = [f"{m['role'].capitalize()}: {m['content']}" for m in ex["messages"]]
            return {"input": "\n".join(parts), "output": ""}
    
    # Completion text
    if "text" in ex:
        return {"input": "", "output": ex["text"]}
    
    return {"input": "", "output": ""}

def load_and_process_datasets(file_paths, weights=None):
    """Optimized dataset loading with memory efficiency"""
    datasets = []
    
    for i, file_path in enumerate(file_paths):
        abs_path = project_root / file_path
        if not abs_path.exists():
            logger.warning(f"Dataset not found: {abs_path}")
            continue
            
        try:
            # Stream dataset to avoid memory issues
            dataset = load_dataset(
                "json", 
                data_files=str(abs_path), 
                split="train",
                streaming=False  # Set to True for very large datasets
            )
            
            # Normalize and filter empty examples
            dataset = dataset.map(normalize_example)
            dataset = dataset.filter(lambda x: len(x["input"].strip()) > 0 or len(x["output"].strip()) > 0)
            
            datasets.append(dataset)
            logger.info(f"✅ Loaded {len(dataset)} samples from {file_path}")
            
        except Exception as e:
            logger.error(f"❌ Error loading {file_path}: {e}")
            continue
    
    return datasets

print("📥 Loading training datasets...")
train_datasets = load_and_process_datasets(config["train_files"])
eval_datasets = load_and_process_datasets(config.get("eval_files", []))

# Create weighted interleaved dataset
if len(train_datasets) > 1:
    weights = config.get("train_weights", [1.0/len(train_datasets)] * len(train_datasets))
    train_dataset = interleave_datasets(train_datasets, probabilities=weights, seed=42)
else:
    train_dataset = train_datasets[0] if train_datasets else None

eval_dataset = eval_datasets[0] if eval_datasets else None

if train_dataset is None:
    raise ValueError("No training datasets could be loaded!")

dataset_dict = {"train": train_dataset}
if eval_dataset:
    dataset_dict["eval"] = eval_dataset

dataset = DatasetDict(dataset_dict)
print(f"📊 Final dataset sizes - Train: {len(dataset['train'])}, Eval: {len(dataset['eval']) if eval_dataset else 0}")

# ==============================================================
# 🎯 TOKENIZATION OPTIMIZATION
# ==============================================================

def smart_tokenize(batch):
    """Optimized tokenization with efficient padding"""
    texts = []
    for i, o in zip(batch["input"], batch["output"]):
        # Enhanced prompt formatting for Agent AI
        if i.strip() and o.strip():
            text = f"{tokenizer.bos_token}{i}\n\n### Response:\n{o}{tokenizer.eos_token}"
        elif i.strip():
            text = f"{tokenizer.bos_token}{i}{tokenizer.eos_token}"
        else:
            text = f"{tokenizer.bos_token}{o}{tokenizer.eos_token}"
        texts.append(text)
    
    # Tokenize without padding first
    tokenized = tokenizer(
        texts,
        truncation=True,
        max_length=config["max_seq_length"],
        padding=False,  # Will pad in collator
        add_special_tokens=False  # We manually added bos/eos
    )
    
    return tokenized

print("🔤 Tokenizing datasets...")
tokenized_datasets = dataset.map(
    smart_tokenize, 
    batched=True, 
    remove_columns=list(dataset["train"].features),
    batch_size=1000  # Process in batches for efficiency
)

# ==============================================================
# 🤖 MODEL LOADING & LORA OPTIMIZATION
# ==============================================================

print("🧠 Loading model with optimized QLoRA configuration...")

# Optimized quantization config for 8-bit
quant_cfg = BitsAndBytesConfig(
    load_in_8bit=True,
    llm_int8_enable_fp32_cpu_offload=True,  # Better stability
    llm_int8_skip_modules=["lm_head"]  # Keep lm_head in fp32 for stability
)

model = AutoModelForCausalLM.from_pretrained(
    model_name_or_path,
    quantization_config=quant_cfg,
    device_map="auto",
    trust_remote_code=True,
    torch_dtype=torch.float16,
)

# Resize embeddings for new tokens
model.resize_token_embeddings(len(tokenizer))

# Prepare model for k-bit training
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

# Optimized LoRA configuration for Agent AI
lora_config = LoraConfig(
    r=config["lora_r"],
    lora_alpha=config["lora_alpha"],
    target_modules=[
        "q_proj", "k_proj", "v_proj", "o_proj",
        "up_proj", "down_proj", "gate_proj",
        "lm_head"  # Important for Agent AI token prediction
    ],
    lora_dropout=config["lora_dropout"],
    bias="none",
    task_type="CAUSAL_LM",
    modules_to_save=["embed_tokens", "lm_head"]  # Train these fully
)

model = get_peft_model(model, lora_config)

# Enable gradient checkpointing for memory efficiency
model.gradient_checkpointing_enable()

print("✅ Model loaded and LoRA configured successfully!")
print(f"📈 Trainable parameters: {model.print_trainable_parameters()}")

# ==============================================================
# ⚙️ TRAINING ARGUMENTS OPTIMIZATION
# ==============================================================

# Custom data collator for efficient padding
class SmartDataCollator(DataCollatorForLanguageModeling):
    def __call__(self, features):
        batch = super().__call__(features)
        # Ensure all tensors have the same length
        max_len = max(len(x) for x in batch["input_ids"])
        for key in ["input_ids", "attention_mask", "labels"]:
            batch[key] = [x + [self.tokenizer.pad_token_id] * (max_len - len(x)) for x in batch[key]]
            batch[key] = torch.tensor(batch[key], dtype=torch.long)
        return batch

data_collator = SmartDataCollator(
    tokenizer=tokenizer,
    mlm=False,
    pad_to_multiple_of=8,  # Optimize for tensor cores
)

# Optimized training arguments
training_args = TrainingArguments(
    output_dir=output_dir,
    deepspeed="src/finetune/ds_config.json",
    
    # Batch configuration
    per_device_train_batch_size=config["train_batch_size"],
    per_device_eval_batch_size=config["eval_batch_size"],
    gradient_accumulation_steps=config["gradient_accumulation_steps"],
    
    # Optimization
    learning_rate=config["learning_rate"],
    weight_decay=0.01,
    max_grad_norm=1.0,
    optim="adamw_8bit",  # Use 8-bit AdamW
    
    # Scheduling
    lr_scheduler_type="cosine",
    warmup_steps=config["warmup_steps"],
    
    # Training duration
    max_steps=config["max_steps"],
    
    # Evaluation & checkpointing
    evaluation_strategy="steps" if eval_dataset else "no",
    eval_steps=config["save_steps"] // 2,  # Evaluate more frequently
    save_strategy="steps",
    save_steps=config["save_steps"],
    save_total_limit=3,
    load_best_model_at_end=True if eval_dataset else False,
    
    # Logging
    logging_steps=config["logging_steps"],
    report_to="none",
    
    # FP16 configuration
    fp16=config["fp16"],
    bf16=False,  # Keep as False for RTX 4060
    
    # Memory optimization
    gradient_checkpointing=True,
    dataloader_pin_memory=False,  # Set to False for memory efficiency
    dataloader_num_workers=0,  # Set to 0 to avoid multiprocessing issues
    remove_unused_columns=False,
    
    # Early stopping
    metric_for_best_model="eval_loss" if eval_dataset else None,
    greater_is_better=False if eval_dataset else None,
)

# ==============================================================
# 🚀 TRAINER SETUP
# ==============================================================

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_datasets["train"],
    eval_dataset=tokenized_datasets.get("eval"),
    tokenizer=tokenizer,
    data_collator=data_collator,
    callbacks=[
        EarlyStoppingCallback(
            early_stopping_patience=3,
            early_stopping_threshold=0.01
        )
    ] if eval_dataset else [],
)

# ==============================================================
# 🏃‍♂️ TRAINING EXECUTION
# ==============================================================

print("🎯 Starting optimized training for Agent AI Developer...")
print(f"📋 Configuration:")
print(f"   - Model: {model_name_or_path}")
print(f"   - Max sequence length: {config['max_seq_length']}")
print(f"   - Trainable parameters: {sum(p.numel() for p in model.parameters() if p.requires_grad):,}")
print(f"   - Total steps: {config['max_steps']}")
print(f"   - Effective batch size: {config['train_batch_size'] * config['gradient_accumulation_steps']}")

# Start training
train_result = trainer.train()

# ==============================================================
# 💾 MODEL SAVING OPTIMIZATION
# ==============================================================

print("💾 Saving final model...")

# Save the model and tokenizer
trainer.save_model(output_dir)
tokenizer.save_pretrained(output_dir)

# Save training metrics
metrics_path = os.path.join(output_dir, "training_metrics.json")
with open(metrics_path, "w") as f:
    json.dump(train_result.metrics, f, indent=2)

print("✅ Training completed successfully!")
print(f"📁 Model saved to: {output_dir}")