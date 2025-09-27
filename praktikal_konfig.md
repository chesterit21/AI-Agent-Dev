# Dokumentasi lengkap — konfigurasi & panduan fine-tuning (QLoRA / PEFT)

Mantap bro — ini dokumentasi lengkap dan praktis untuk `train_config.json` yang lo kasih, plus rekomendasi **apa yang harus diubah** tergantung ukuran base model ( <1B, \~2B, 3B, 7B, 9B ). Saya jelaskan secara detil, praktikal, dan langsung bisa lo pakai.

---

## 1 — File `train_config.json` (yang lo kirim)

```json
{
  "model_name_or_path": "models/Qwen2.5-Coder-1.5B-Instruct",
  "train_files": [
    "data/processed/instruction.jsonl",
    "data/processed/completion.jsonl",
    "data/processed/chat.jsonl",
    "data/processed/wizardcoder.jsonl",
    "data/processed/evolinstruct.jsonl"
  ],
  "eval_files": [
    "data/processed/evaluation/evaluation_instruction.jsonl",
    "data/processed/evaluation/evaluation_completion.jsonl",
    "data/processed/evaluation/evaluation_chat.jsonl",
    "data/processed/evaluation/evaluation_wizardcoder.jsonl",
    "data/processed/evaluation/evaluation_evolinstruct.jsonl"
  ],
  "train_weights": [0.2, 0.5, 0.2, 0.05, 0.05],
  "output_dir": "models/finetuned/SFCore-QC-1.5B-ID",
  "max_seq_length": 1025,
  "max_steps": 500,
  "train_batch_size": 1,
  "eval_batch_size": 1,
  "gradient_accumulation_steps": 8,
  "learning_rate": 1e-4,
  "warmup_steps": 50,
  "logging_steps": 10,
  "save_steps": 100,
  "fp16": true,
  "lora_r": 16,
  "lora_alpha": 32,
  "lora_dropout": 0.15,
  "bits": 8
}
```

### Penjelasan field — singkat & jelas

- **model_name_or_path** — path ke base model (local atau HF). Pastikan folder & model ada dan kompatibel dengan `trust_remote_code` jika model custom.
- **train_files** — list file JSONL per-format. Lo sudah pakai desain per-format (instruction, completion, chat, wizard, evol) → bagus.
- **eval_files** — list file evaluation (biasanya sample kecil per format).
- **train_weights** — probabilitas sampling/interleave untuk setiap file `train_files` (urutan harus sinkron). Jika `interleave_datasets` dipakai, weights mengontrol frekuensi contoh tiap dataset masuk ke batch.
- **output_dir** — tempat model (PEFT adapter + tokenizer) disimpan.
- **max_seq_length** — panjang token input (sesuaikan dengan kemampuan model/context window). 1025 ok untuk sebagian model; kalau base model support 2048/4096, bisa naik.
- **max_steps** — jumlah langkah training (ini test-run kecil). Untuk training final biasanya ratusan ribu token/ beberapa ribu steps.
- **train_batch_size** / **eval_batch_size** — per-device batch. Efektif batch = train_batch_size \* gradient_accumulation_steps \* world_size.
- **gradient_accumulation_steps** — untuk menambah batch efektif tanpa menaikkan VRAM.
- **learning_rate** — LR awal. Lo set `1e-4` — agak agresif untuk LoRA/QLoRA pada beberapa base model; saya sertakan rekomendasi di bawah.
- **warmup_steps** — warmup scheduler.
- **logging_steps / save_steps** — frekuensi log & checkpoint.
- **fp16** — mixed precision. Aktifkan kalau GPU mendukung (lebih efisien).
- **lora_r** — rank (dim reducer) untuk LoRA. 8–32 biasanya.
- **lora_alpha** — scaling factor.
- **lora_dropout** — dropout di adapter.
- **bits** — quantization (8 atau 4 biasanya). 8-bit lebih aman dan kompatibel; 4-bit (nf4) hemat VRAM tapi sedikit lebih rumit.

---

## 2 — Best-practice umum (pipeline & safety)

1. **Dataset kebersihan** — pastikan setiap JSONL entry valid dan non-empty. `dataset_prep_jsonl.py` sebaiknya hanya membuat eval/val splitted files, training files tetap tetap _as-is_.
2. **Token konsistensi** — pastikan tokenizer & model align (pad/eos). Jika ada warning tentang token, biasanya Trainer auto-fixes, tapi lebih baik set `tokenizer.pad_token = tokenizer.eos_token`.
3. **Disable tokenizer parallelism** (hindari banyak warning):

   ```bash
   export TOKENIZERS_PARALLELISM=false
   ```

   atau di script `os.environ["TOKENIZERS_PARALLELISM"]="false"`.

4. **Jangan gabung format yang tidak dinormalisasi dalam 1 file** — tetap pakai multi-file per-format dan `interleave_datasets` dengan `train_weights`.
5. **Monitoring** — pakai `logging_steps` & `eval_steps`. Aktivkan `load_best_model_at_end=True` + `EarlyStoppingCallback`.
6. **Checkpoint & resume** — Trainer menyimpan checkpoint; gunakan `trainer.train(resume_from_checkpoint=checkpoint_path)` untuk melanjutkan.
7. **Simpan adapter (PEFT)** — setelah training, `model.save_pretrained(output_dir)` menyimpan adapter. Untuk inference, muat base model + `PeftModel.from_pretrained(...)`.

---

## 3 — Troubleshooting singkat (yang lo temui)

- `NameError: _disable_dynamo_if_unsupported` → conflict DeepSpeed vs Torch. Solusi: **disable deepspeed** (environment var) atau **upgrade deepspeed** / downgrade torch. Simpel: `ACCELERATE_USE_DEEPSPEED=0`.
- Tokenizers fork warnings → set `TOKENIZERS_PARALLELISM=false`.
- `use_cache=True incompatible with gradient checkpointing` → normal; system sets `use_cache=False`.
- BitsAndBytes warnings about MatMul cast → expected in quantized training.

---

## 4 — Inference & cara gunakan model hasil LoRA/QLoRA

- **Load adapter for inference (recommended)**:

```python
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel

tokenizer = AutoTokenizer.from_pretrained("models/Qwen2.5-Coder-1.5B-Instruct")
base = AutoModelForCausalLM.from_pretrained("models/Qwen2.5-Coder-1.5B-Instruct", load_in_8bit=True, device_map="auto")
model = PeftModel.from_pretrained(base, "models/finetuned/SFCore-QC-1.5B-ID")
model.eval()
```

- **Merge adapters into base model**: PEFT menyediakan cara untuk mendump/merge adapter ke model (so it becomes a normal model) — biasanya proses ini dilakukan jika lo mau deploy single merged model. (Implementation detail tergantung versi PEFT — cek docs / `PeftModel.merge_and_unload()` atau `peft` utilities.)

---

## 5 — Rekomendasi hyperparameter & hardware per ukuran base model

> Semua angka di bawah adalah **perkiraan** praktis. Setiap cluster/GPU/implementation bisa berbeda — treat as starting point and test.

### A. Base model **< 1B** parameter (e.g., 125M, 350M, 750M)

- **Hardware**: 8–16 GB GPU (RTX 3090 / 4090 / A5000/4070) cukup untuk fp16 fine-tuning.
- **Quantization**: `bits=8` atau no quant( fp16 ) — 8-bit optional.
- **Batch & Accumulation**: `train_batch_size` 4–8, `grad_accum` 1–4 (effective batch 8–32).
- **Learning rate**: 5e-5 → 2e-4 (LR relatif toleran). Untuk LoRA set _2e-4 → 1e-4_.
- **LoRA r/alpha/dropout**: `r=8–16`, `alpha=16–32`, `dropout=0.05–0.15`.
- **Seq length**: 512–1024 (sesuaikan data).
- **Steps**: For decent tuning: 1k–10k steps depending dataset size.

**Kenapa**: small models but fewer memory needs; LoRA still helps.

---

### B. Base model **\~1–2.5B** (misal 1.5B / 2.5B)

- **Hardware**: 16–24 GB GPU recommended. Single 24GB (RTX 3090/ A5000 / A100-40) ideal.
- **Quantization**: prefer `bits=8`. 4-bit (nf4) possible but test for stability.
- **Batch & Accumulation**: `train_batch_size` 1–2 + `grad_accum` 8–16 (effective batch 8–32).
- **Learning rate**: safer to use `2e-5 → 5e-5` for LoRA; if using higher r, LR can be slightly higher but be cautious.
- **LoRA r/alpha/dropout**: `r=8–16`, `alpha=16–32`, `dropout=0.1–0.2`.
- **Seq length**: 1024–2048 if model supports.
- **Steps**: 2k–20k (trial then scale).

**Praktik**: 1.5B model lo pakai `bits=8` + LoRA r=16 itu valid. Jika loss naik, turunkan LR ke 2e-5.

---

### C. Base model **\~3B**

- **Hardware**: Prefer 24GB GPU (A100 40GB preferable) or multi-GPU with ZeRO/DeepSpeed.
- **Quantization**: strongly recommend 4-bit QLoRA (bnb nf4) or 8-bit if 4-bit unstable.
- **Batch & Accumulation**: `train_batch_size` 1 + `grad_accum` 8–16.
- **Learning rate**: `1e-5 → 3e-5` for LoRA (conservative).
- **LoRA r/alpha/dropout**: `r=8–16`, `alpha=16–32`.
- **Seq length**: 1024–2048.
- **Steps**: 2k–50k depending data.

**Catatan**: 3B model tanpa quantization akan butuh >12GB just for weights (fp16 \~6GB for weights + activation overhead). QLoRA 4-bit widely used to run 3B on a single 24GB GPU.

---

### D. Base model **\~7B**

- **Hardware**: Ideally 24GB GPU with QLoRA-4bit + activation checkpointing; 40GB+ strongly recommended if not quantizing or for faster training.
- **Quantization**: **4-bit (nf4)** strongly recommended for single-GPU training.
- **Batch & Accumulation**: `train_batch_size` 1 + `grad_accum` 8–32.
- **Learning rate**: `1e-5 → 3e-5`.
- **LoRA r/alpha/dropout**: `r=8–16` (smaller r ok), `alpha=16–32`.
- **Seq length**: 1024–2048.
- **Steps**: 2k–50k; more steps needed for diverse dataset.

**Deployment note**: for 7B with full fp16 training, multi-GPU + Deepspeed ZeRO3 required.

---

### E. Base model **\~9B (dan >7B up to 13B)**

- **Hardware**: Multi-GPU (24GB+) or specialized 80GB GPU (A100 80GB) OR distributed ZeRO+CPU offload.
- **Quantization**: 4-bit QLoRA mandatory for single 24GB GPU (but training still tight); multi-GPU recommended.
- **Batch & Accumulation**: `train_batch_size` 1, `grad_accum` large.
- **Learning rate**: `1e-6 → 2e-5` conservative.
- **LoRA**: `r=4–16` depending budget — smaller r to save compute.
- **Seq length**: 1024–2048.
- **Steps**: many thousands; tune gradually.

**Kesimpulan**: di atas 7B, biaya infra & engineering complexity naik signifikan — quantization + ZeRO/DeepSpeed + multi-node sering jadi kebutuhan.

---

## 6 — Praktikal tuning rules (quick cheatsheet)

- **Loss naik di awal**:

  - turunkan LR (contoh 1e-4 → 2e-5)
  - turunkan completion weight (kalau dataset noisy)
  - periksa dataset kualitas (empty outputs / broken tokens)

- **LR start**:

  - LoRA small models: `2e-5 → 5e-5`
  - Larger models (7B+): `1e-6 → 2e-5`

- **LoRA rank**:

  - small models <1B: `r=8–16`
  - medium 1–3B: `r=8–16`
  - large 7–13B: `r=4–8` (supply constraints)

- **Batch sizing**: keep effective batch >= 8 if possible for stable gradients.
- **Evaluation**: monitor `eval_loss` not only `train_loss`. Use `load_best_model_at_end=True`.
- **Early stopping**: use `EarlyStoppingCallback(early_stopping_patience=2–5)`.

---

## 7 — Experiment design & dataset proportion reminder

- Lo sudah putuskan `train_weights` = `[0.2, 0.5, 0.2, 0.05, 0.05]` → artinya model akan see completion 50% time.

  - Jika target adalah **Code Fixer / Reasoner**, turunkan completion dan naikkan instruction + evol/wizard.

- Always run small sanity test (500 steps) → evaluate trends, then scale to longer runs.

---

## 8 — Checkpoints, resume, callbacks — contoh snippet

**EarlyStopping + resume example**

```python
from transformers import EarlyStoppingCallback

training_args = TrainingArguments(
    ...,
    load_best_model_at_end=True,
    metric_for_best_model="eval_loss",
    greater_is_better=False,
)

trainer = Trainer(..., callbacks=[EarlyStoppingCallback(early_stopping_patience=3)])
# resume if checkpoint exists
trainer.train(resume_from_checkpoint="models/finetuned/SFCore-QC-1.5B-ID/checkpoint-200")
```

---

## 9 — Deployment & inference fast-check

- After finish: `model.save_pretrained(output_dir)` + `tokenizer.save_pretrained(output_dir)`.
- To inference later on a cheap machine, prefer **keep adapter only** and load base model quantized + PeftModel.from_pretrained (adapter). This is much smaller than saving entire fine-tuned full-precision weights.

---

## 10 — Checklist final sebelum run (tindakan recommended)

- [ ] Pastikan semua `data/processed/*.jsonl` valid (no empty lines, consistent keys).
- [ ] Set `TOKENIZERS_PARALLELISM=false` env.
- [ ] Set `ACCELERATE_USE_DEEPSPEED=0` kecuali butuh deepspeed & sudah kompatibel.
- [ ] Adjust `learning_rate` turun dulu: `2e-5` recommended for 1–3B with LoRA.
- [ ] Start quick run: `max_steps=500` & `eval_steps=50` to see trend.
- [ ] Check logs: `train_loss` & `eval_loss`. If eval loss improves → continue longer run.
- [ ] Save checkpoints & test inference from checkpoint.

---

## 11 — Rekomendasi konfigurasi contoh per-size (copy-paste-ready)

**For 1.5B (your current)** — conservative:

```json
{
  "learning_rate": 2e-5,
  "train_batch_size": 1,
  "gradient_accumulation_steps": 8,
  "lora_r": 16,
  "bits": 8,
  "max_seq_length": 1025
}
```

**For 3B (single 24GB GPU, QLoRA 4-bit)**:

```json
{
  "learning_rate": 2e-5,
  "train_batch_size": 1,
  "gradient_accumulation_steps": 16,
  "lora_r": 8,
  "bits": 4,
  "max_seq_length": 2048
}
```

**For 7B (single 24GB with nf4 & checkpointing)**:

```json
{
  "learning_rate": 1e-5,
  "train_batch_size": 1,
  "gradient_accumulation_steps": 32,
  "lora_r": 8,
  "bits": 4,
  "max_seq_length": 2048
}
```

**For <1B small model (8–16GB GPU)**:

```json
{
  "learning_rate": 5e-5,
  "train_batch_size": 4,
  "gradient_accumulation_steps": 2,
  "lora_r": 16,
  "bits": 8,
  "max_seq_length": 1024
}
```

---

## 12 — Penutup & rekomendasi tindakan sekarang

- Kalau lo sedang testing dan loss sempat naik lalu turun: itu normal.
- Jika mau aman: **turunkan LR** ke 2e-5 dan lanjutkan beberapa eval cycles.
- Kalau mau final training (deployable), scale steps jauh lebih besar dan pantau `eval_loss` + human evaluation on validation files (especially for code correctness).

---

Mau gue buatkan:

- 1. **`train_config.json` presets** untuk tiap model size (file terpisah), atau
- 2. **script inference** cepat (`test_inference.py`) untuk load trained adapter dan coba beberapa prompt `IMemoryCache`?

Pilih salah satu — gue langsung prepare file siap pakai.
