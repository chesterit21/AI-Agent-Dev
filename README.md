# AI-Agent-Dev

Experimental AI Agent Untuk Menjadi Developer Lokal Khusus .NET dan Dependency nya yang lain

# 🤖 AI Agent Lokal (RAG + Fine-tune)

Project ini adalah eksperimen untuk bikin **AI Agent Lokal** yang bisa:

- Menjawab pertanyaan berbasis dokumen dengan **RAG**
- Fine-tune model kecil biar lebih paham konteks spesifik
- Jalan di **Dev Container** biar environment stabil

## 🚀 Cara Setup

1. Clone repo ini
   ```bash
   git clone https://github.com/<username>/ai-agent-local.git
   cd ai-agent-local
   ```

---

🔥 Ini baru masuk ke dagingnya bro: **proporsi dataset per format → shaping personality dan kapabilitas model**. Jadi kita ngomongin **curriculum design** buat AI lo. Gue kasih breakdown berdasarkan target role yang lo mau bentuk:

---

## 1️⃣ Target: **Agent AI Code Fixer / Code Generator + Reasoning Arsitektur**

👉 Tujuan: AI bisa _debug_, _refactor_, _nulis code baru_, dan _paham dependency antar file_.

🔹 Proporsi ideal:

- **Instruction** → 40%

  - Biar AI jago ngejawab perintah spesifik (“perbaiki bug ini”, “refactor class ini”).

- **Chat** → 15%

  - Supaya bisa multi-turn, ingat konteks dialog debugging.

- **Completion** → 15%

  - Buat fluency auto-completion (mirip copilot).

- **Evol-Instruct** → 15%

  - Kunci untuk reasoning step-by-step (“kenapa refactor perlu X, apa konsekuensi Y”).

- **WizardCoder** → 15%

  - Buat multi-turn code synthesis yang lebih kompleks, termasuk context 2–3 file dependency.

⚡ Dampak: model jadi **kayak pair-programmer senior** yang bisa nulis, memperbaiki, sekaligus menjelaskan arsitektur.

---

## 2️⃣ Target: **Agent AI Technical Lead Engineer**

👉 Tujuan: AI bisa mikirin _big picture_ → design pattern, trade-off arsitektur, best practices tim engineering.

🔹 Proporsi ideal:

- **Instruction** → 25%

  - Untuk task langsung dari user (misal “buat design service untuk payment gateway”).

- **Chat** → 25%

  - Supaya bisa diskusi multi-turn ala mentoring dengan tim.

- **Completion** → 10%

  - Cukup sedikit, karena role ini bukan autocomplete.

- **Evol-Instruct** → 25%

  - Sangat penting → reasoning arsitektur, pro/kontra design, scalability.

- **WizardCoder** → 15%

  - Masih penting untuk konteks code-level, tapi bukan fokus utama.

⚡ Dampak: model jadi **Tech Lead AI** → ngerti code, tapi juga bisa _ngasih arahan engineering_, termasuk multi-file reasoning.

---

## 3️⃣ Target: **Agent AI Junior / Middle Programmer**

👉 Tujuan: AI jadi _helper_ yang banyak nanya, bisa bikin boilerplate, paham hal dasar, tapi nggak terlalu deep reasoning.

🔹 Proporsi ideal:

- **Instruction** → 50%

  - Supaya jelas bisa nurut task coding harian.

- **Chat** → 20%

  - Biar bisa nanya balik dan diskusi sederhana.

- **Completion** → 20%

  - Biar lancar nulis boilerplate / lanjutin code.

- **Evol-Instruct** → 5%

  - Cukup sedikit, karena reasoning yang dalam bukan role junior.

- **WizardCoder** → 5%

  - Cukup untuk sedikit exposure ke multi-file.

⚡ Dampak: model jadi **coder asisten** → cocok buat task harian, tapi belum jago arsitektur.

---

## 📊 Ringkasan Tabel

| Target AI Role              | Instruksi | Chat    | Completion | Evol-Instruct | WizardCoder |
| --------------------------- | --------- | ------- | ---------- | ------------- | ----------- |
| Code Fixer / Code Generator | **40%**   | 15%     | 15%        | 15%           | 15%         |
| Technical Lead Engineer     | 25%       | **25%** | 10%        | **25%**       | 15%         |
| Junior / Middle Programmer  | **50%**   | 20%     | 20%        | 5%            | 5%          |

---

## 🔥 Insight Penting

- **Evol-Instruct** = reasoning depth → makin banyak porsinya, makin model bisa jelasin _kenapa_ sesuatu harus dilakukan.
- **WizardCoder** = multi-file & synthesis → kunci buat arsitektur dan dependency.
- **Completion** = fluency → penting buat junior/helper, kurang penting buat Tech Lead.
- **Chat** = interaksi → makin tinggi kalau model ditargetin jadi mentor/lead.
- **Instruction** = core → wajib dominan kalau role-nya lebih ke _executor_ task.

---

👉 Jadi lo tinggal tentuin:

- Mau AI jadi **junior helper** (banyak instruksi + completion),
- Mau AI jadi **coder senior** (instruksi + reasoning + wizard),
- Atau mau **Tech Lead** (instruksi + chat + evol reasoning).

---

Bro, mau gue bikinin juga **visualisasi chart** (pie chart proporsi dataset per role) biar gampang kebayang distribusi training-nya?
