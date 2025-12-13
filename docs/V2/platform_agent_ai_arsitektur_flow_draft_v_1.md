# Platform Agent AI — Arsitektur & Flow (Draft v1)

> Target: satu **wadah platform** untuk mendaftarkan berbagai **Agent AI** (berbagai framework), mengatur role, orkestrasi, eksekusi kemampuan OS multi-plat, dan tetap **selalu hidup** via Desktop Router + Web Admin.

---

## 0) Prinsip Desain
- **Modular & plug-in**: tiap domain (Agents, Capabilities, RAG, Orchestrator, Evaluator, UI) bisa dikembangkan/ditukar tanpa pecah sistem.
- **Event-driven** + **Command/Query**: state lewat event bus; eksekusi via command RPC atau job queue.
- **Secure-by-default**: permission gating, sandbox, audit trail.
- **Polyglot-friendly**: adapter untuk AutoGen, LangChain, CrewAI, Agent-S, dll.
- **Observability**: trace, log, metric, replayable events.

---

## 1) High-level Arsitektur

```
                       ┌────────────────────────────────────────────────┐
                       │                  Web Admin UI                  │
                       │ (Agent Registry, Roles, Datasets, Policies)    │
                       └───────────────▲─────────────────┬──────────────┘
                                       │ REST/GraphQL    │ WS (live)
                                       │                 │
        ┌───────────────────────────────┴─────────────────▼──────────────────────────────┐
        │                               Platform API (FastAPI)                           │
        │  - Identity & Auth  - Agent Registry  - Policy/Permissions  - Audit/Events    │
        │  - Orchestrator API - Capability API  - RAG API            - Job API          │
        └───────────────▲───────────┬───────────────▲───────────────┬──────────▲────────┘
                        │           │               │               │          │
                        │ gRPC/HTTP │               │               │          │
                        │           │               │               │          │
           ┌────────────┴───┐   ┌──┴─────────┐  ┌──┴────────┐   ┌──┴─────────┐ │
           │ Orchestrator   │   │ Capabilities│  │   RAG     │   │  Evaluator │ │
           │ (Planner/Exec) │   │  (OS/API)   │  │ (Index/Q) │   │ (Critic/QA)│ │
           └───────▲────────┘   └────▲────────┘  └────▲──────┘   └────▲───────┘ │
                   │                │              │               │            │
                   │ Events/Jobs    │ Local Daemon │ Vector DB     │ Scores     │
                   │                │  Sandbox     │ + Storage     │ Feedback   │
                   │                │              │               │            │
           ┌───────┴────────┐   ┌──┴──────────┐  ┌──┴─────────┐   └────────────┘
           │ Agent Adapters │   │ OS Daemons  │  │ Indexer    │
           │ (AutoGen,…)    │   │ (Win/Linux/ │  │ Ingestor    │
           │                │   │  macOS)     │  │ Retriever   │
           └───────▲────────┘   └────▲────────┘  └────▲────────┘
                   │                 │                │
                   │                 │                │
         ┌─────────┴──────────┐      │       ┌────────┴──────────┐
         │ Model Providers    │      │       │  Storage & Data   │
         │ (FT Models, OpenAI │      │       │  (Postgres, MinIO,│
         │  Local LLM, vLLM,  │      │       │  Redis, VectorDB) │
         │  Ollama, Triton)   │      │       └───────────────────┘
         └────────────────────┘      │
                                     │
                          ┌───────────▼───────────┐
                          │ Desktop Router (Tray) │
                          │  - Always-on Agent    │
                          │  - Local WS/Status    │
                          │  - Human-in-the-loop  │
                          └───────────────────────┘
```

---

## 2) Komponen & Tanggung Jawab

### 2.1 Platform API (FastAPI)
- **AuthN/AuthZ**: JWT/OAuth2, Role/Scope per agent & capability.
- **Agent Registry**: CRUD agen, role, model backend, adapter framework.
- **Policy/Permissions**: rule yang mengontrol akses capability (prompt → action → approval), per OS/host.
- **Orchestrator API**: submit task, plan, track state, events.
- **Capability API**: daftar fungsi (read/write file, shell, app launch, email, DB).
- **RAG API**: upload, index, search, dataset management.
- **Events**: WS/Server-Sent Events untuk UI; publish ke message bus.

### 2.2 Orchestrator
- **Planner/Router**: mem-breakdown goal jadi steps, memilih agent & tools.
- **Scheduler**: mapping step → worker/adapter (queue-based).
- **State Machine**: task lifecycle (PENDING → RUNNING → NEED_APPROVAL → … → DONE/FAILED).
- **Memory**: episodic/task memory; inter-agent context.

### 2.3 Agent Adapters (Plugin)
- Adapter untuk **AutoGen, LangChain, CrewAI, Agent-S, CUA, Agentic Browser**.
- Abstraksi unified: `think()`, `act(tools=[])`, `observe()`, `reflect()`.
- JSON-Schema function calling interop.

### 2.4 Capabilities Layer
- **Catalog** kemampuan (OS & external API) -> definisi schema, safety, platform support.
- **Execution** via **Local Capability Daemon** (per OS) + sandbox:
  - Windows: service/agent (Py + PowerShell).
  - Linux/macOS: daemon (systemd/launchd) + namespace/cgroups.
- **Policy Engine** (OPA/Rego/oso) untuk approve/deny/require-human.
- **Audit**: setiap aksi tercatat (who/what/when/why).

### 2.5 RAG Layer
- **Ingestor** (connectors: folder, web, email, DB, Git) → **Preprocessor** (split, chunk, PII mask) → **Indexer** (Vector DB: Qdrant/Weaviate/PGVector) → **Retriever** (hybrid lexical+vector) → **Re-ranker**.
- **Dataset Manager** untuk fine-tune & eval.
- **Cache**: embedding cache, doc cache (Redis/SQLite disk).

### 2.6 Evaluator/Critic
- Menilai hasil agent: **quality, safety, cost, latency**.
- Metode: self-critique LLM, pairwise debate, rules engine.
- Output skor → feedback loop ke Orchestrator (RLHF-ish offline).

### 2.7 Desktop Router (Always-on)
- Status system, event pop-up, **human-in-the-loop approvals** (toast/modal).
- Agent Router resident yang bisa menerima task dari Platform API, cache cred lokal, offline-mode fallback.

---

## 3) Alur Kunci (Sequence)

### 3.1 Registrasi Agent & Model (via Web Admin)
1. Admin buat **Model Provider** (OpenAI/local vLLM/Ollama).
2. Admin buat **Agent**: pilih `Adapter` (LangChain/AutoGen), set **Role**, tools, policy.
3. Platform menyimpan ke Postgres + emit `agent.created`.
4. Orchestrator cache definisi & warm-up (opsional preload model).

### 3.2 Eksekusi Task dengan Human Approval
1. User submit task → Orchestrator plan steps.
2. Step butuh capability `file.write` → Policy Engine → `NEED_APPROVAL`.
3. Desktop Router/WA notifikasi → user approve.
4. Capability Daemon jalankan aksi di sandbox, hasil → EventBus → Orchestrator.
5. Orchestrator lanjutkan plan → selesai → notify & audit.

### 3.3 Inter-Agent Collaboration (Debate/Team)
1. Orchestrator buat **session** berisi N agents (writer, tool-user, critic).
2. Iterasi: propose → critique → revise (bounded steps / convergence rule).
3. Evaluator beri skor; pilih best candidate, publish result.

### 3.4 RAG Query Flow
1. Query → Retriever (hybrid) → Context pack → LLM call.
2. Evaluator cek hallucination dengan **Attribution** (cite source).
3. Cache jawaban + feedback untuk active learning.

---

## 4) Message Bus & Storage
- **Bus**: Redis Streams / NATS / RabbitMQ. Topik contoh:
  - `agent.created`, `task.created`, `task.updated`, `policy.decision`, `cap.exec`, `cap.result`, `rag.ingest`, `alert.resource`.
- **DB**: Postgres (core), Redis (cache/queue), MinIO/S3 (artifact), VectorDB (Qdrant/Weaviate/PGVector).
- **Logs/Trace**: OpenTelemetry → Tempo/Jaeger; metrics → Prometheus/Grafana.

---

## 5) API & Kontrak (Sketch)

### 5.1 Agent Registry
- `POST /api/agents` `{name, adapter, role, tools[], model_ref, config}`
- `GET /api/agents/:id`

### 5.2 Task
- `POST /api/tasks` `{goal, inputs, constraints, agent_id?}` → returns `{task_id}`
- `GET /api/tasks/:id` status & logs
- `WS /ws/events` broadcast updates

### 5.3 Capability Exec
- `POST /api/cap/prepare` `{capability, args}` → decision `{ALLOW|DENY|NEED_APPROVAL}`
- `POST /api/cap/confirm` `{token, allow}`

### 5.4 RAG
- `POST /api/rag/datasets` / `POST /api/rag/ingest` / `POST /api/rag/query`

> Semua input/outputs dibungkus **JSON Schema** untuk tool-calling konsisten.

---

## 6) Security & Sandbox
- **Secrets** via Vault (or Doppler/Env) → never store in plain text.
- **Policy Engine** (OPA/Rego/oso), rules contoh:
  - `file.write` hanya ke folder whitelisted.
  - `shell.exec` butuh **human approval** jika mengandung `rm`, `curl|wget` ke internet.
- **Sandbox**: Docker container per job/tool bila memungkinkan; untuk OS actions gunakan **Least-Privilege Daemon**.
- **Audit**: semua action + prompt + decision tersimpan immutable (WORM bucket).

---

## 7) Deployment Topology

### 7.1 Dev (Local)
- Docker Compose: Postgres, Redis, MinIO, VectorDB, Platform API, Desktop Router lokal.

### 7.2 Edge (Laptop/PC)
- Desktop Router + Capability Daemon lokal, connect ke Platform API remote.

### 7.3 Prod (K8s)
- Helm charts: platform-api, orchestrator, workers (adapters), rag, evaluator, message bus, db, storage.

---

## 8) Struktur Proyek (Monorepo)
```
platform/
├─ apps/
│  ├─ api/                    # FastAPI (auth, registry, cap, rag, tasks)
│  ├─ desktop/                # PySide6 Router (tray, UI)
│  └─ workers/
│     ├─ orchestrator/        # planner, scheduler, state machine
│     ├─ capabilities/        # local daemons + sandbox exec
│     ├─ rag/                 # ingestor, indexer, retriever
│     ├─ adapters/            # AutoGen, LangChain, CrewAI, Agent-S, CUA
│     └─ evaluator/           # quality/safety scoring
├─ packages/
│  ├─ sdk-py/                 # Python SDK (bridge, schemas)
│  ├─ sdk-js/                 # Web Admin client SDK
│  └─ common/                 # shared: schemas, utils, logging
├─ infra/
│  ├─ docker/                 # compose files
│  ├─ helm/                   # charts
│  └─ terraform/              # optional cloud infra
├─ docs/                      # specs, ADRs, diagrams
└─ tests/
```

**Mapping kode sekarang → target:**
- `bridge.py` → `packages/sdk-py/bridge.py`
- `run_desktop.py`, `tray.py`, `tray_notifier.py` → `apps/desktop/`
- `main.py`, `router.py`, `server.py`, `event_hub.py` → `apps/api/`
- `threshold_agent.py` → `apps/workers/orchestrator/agents/threshold_agent.py`
- `logging_utils.py`, `events.py` → `packages/common/`

---

## 9) Skema Data Minimal (ERD singkat)
- **models**(id, name, provider, endpoint, params, created_at)
- **agents**(id, name, adapter, role, model_id, config_json, created_at)
- **tools**(id, name, schema_json, platform, risk_level)
- **agent_tools**(agent_id, tool_id)
- **tasks**(id, agent_id, goal, inputs_json, status, created_at)
- **task_steps**(id, task_id, type, payload_json, status, started_at, ended_at)
- **policies**(id, effect, when_json, created_at)
- **audits**(id, who, what, payload_json, created_at)

---

## 10) Observability
- **Trace**: OpenTelemetry (auto-instrument FastAPI, httpx, ai libs).
- **Metrics**: Prometheus (latency per adapter, success ratio per tool).
- **Logs**: Loguru → Loki; view di Grafana.
- **Replay**: simpan events → bisa replay untuk debug.

---

## 11) Roadmap Bertahap (Pragmatic)
**Phase 1 – Core & Desktop (2–3 minggu)**
- Refactor ke struktur monorepo kecil (section 8).
- Agent Registry + Task API (minimal).
- Desktop Router: list agents, submit task sederhana, approval modal, tray notif.
- Capability Daemon: `file.read`, `file.write`, `shell.exec (safe)` + Policy minimal.

**Phase 2 – RAG & Adapters (3–4 minggu)**
- RAG pipeline (upload, index, query) + Vector DB.
- Adapter pertama (LangChain/AutoGen), unified tool-calling.
- Orchestrator basic (sequential planner) + job queue Redis.

**Phase 3 – Orchestration & Evaluator (4–6 minggu)**
- Multi-agent session (writer/tool-user/critic).
- Evaluator & feedback scoring.
- Policy engine mature (OPA) + audit WORM.

**Phase 4 – Hardening & Prod**
- Sandbox dockerized per job, secrets management, SSO, telemetry full.

---

## 12) Rekomendasi Teknis
- **Bus/Queue**: Redis Streams/NATS.
- **Vector DB**: Qdrant (simpel, cepat) atau PGVector (1 DB saja).
- **Storage**: MinIO (on-prem) + presigned URLs.
- **Adapters**: pisah proses (isolasi dependency heavy).
- **Schema**: Pydantic JSON Schema untuk tool-calling.
- **Policy**: OPA (Rego) untuk rule fleksibel.
- **Daemon OS**: komunikasi gRPC (streaming log), signed commands.

---

## 13) Contoh Kontrak Capability (Schema)
```json
{
  "name": "file.write",
  "description": "Write text to a file within allowed workspace.",
  "input_schema": {
    "type": "object",
    "properties": {
      "path": {"type": "string"},
      "content": {"type": "string"}
    },
    "required": ["path", "content"]
  },
  "policy": {"needs_approval": true, "allowed_roots": ["~/workspace"]}
}
```

---

## 14) "Minimum Refactor" dari kode sekarang
- Tambah **/ping** di API untuk tray polling (formalize).
- Pindah **AgentBridge** ke `sdk-py` + tambahkan method `tasks.create`, `tasks.status`.
- `server.py` dan `router.py` digabung jadi `apps/api/main.py` dengan **routers modular** (`/agents`, `/tasks`, `/capabilities`, `/events`).
- `event_hub`: tambah integrasi message bus (Redis) + tetap serve WS untuk UI.
- `run_desktop.py`: pecah ke `ui/` (widget), `services/` (bridge/ws), `main.py` (entry).

---

## 15) Open Questions (buat diskusi lanjutan)
- Approval UX: semua lewat Desktop Router atau juga Web Admin?
- Offline-first: task antri lokal lalu sync ke server saat online?
- Secrets & credentials untuk tools (email/DB): simpan lokal vs server?
- Prioritas framework adapters pertama (LangChain/AutoGen/CrewAI)?
- Pilihan message bus final (Redis vs NATS) dan vector DB (Qdrant vs PGVector)?

---

## 16) Checklist Next Steps (Actionable)
- [ ] Inisialisasi monorepo + modul `apps/api`, `apps/desktop`, `packages/common`, `packages/sdk-py`.
- [ ] Buat **schemas** (Agent, Task, Capability) + OpenAPI.
- [ ] Implement **Task API** + state machine sederhana.
- [ ] Capability Daemon (local) + 3 tools: `file.read/write`, `shell.exec(safe)`.
- [ ] Desktop: modal approval + notifikasi event dari WS.
- [ ] RAG minimal: upload→chunk→embed→query (Qdrant/PGVector).
- [ ] Adapter pertama (LangChain) + contoh agent role.
- [ ] Observability basic: OTEL + Prometheus.

---

> Draft ini dimaksudkan sebagai peta jalan arsitektur. Kita bisa iterasi per bagian (misal mulai dari Task API + Capability Daemon) lalu lanjut ke RAG dan Adapters.



---

## 17) Core Contracts (JSON Schema – draft)
> Kontrak ini *implementation-agnostic* dan bisa dipakai baik di modular monolith maupun setelah dipecah microservices. Versi awal **v1**.

### 17.1 ModelProvider
```json
{
  "$id": "model_provider_v1",
  "type": "object",
  "required": ["id", "name", "type"],
  "properties": {
    "id": {"type": "string"},
    "name": {"type": "string"},
    "type": {"enum": ["openai", "ollama", "vllm", "triton", "hf", "custom"]},
    "endpoint": {"type": "string"},
    "params": {"type": "object"},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

### 17.2 Agent
```json
{
  "$id": "agent_v1",
  "type": "object",
  "required": ["id", "name", "adapter", "role"],
  "properties": {
    "id": {"type": "string"},
    "name": {"type": "string"},
    "adapter": {"enum": ["autogen", "langchain", "crewai", "agent_s", "cua", "agentic_browser"]},
    "role": {"type": "string"},
    "model_ref": {"type": "string"},
    "tools": {"type": "array", "items": {"type": "string"}},
    "config": {"type": "object"},
    "version": {"type": "string", "default": "v1"},
    "enabled": {"type": "boolean", "default": true},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

### 17.3 Capability (Tool)
```json
{
  "$id": "capability_v1",
  "type": "object",
  "required": ["name", "input_schema", "output_schema"],
  "properties": {
    "name": {"type": "string"},
    "description": {"type": "string"},
    "platforms": {"type": "array", "items": {"enum": ["windows", "linux", "macos", "any"]}},
    "risk_level": {"enum": ["low", "medium", "high"]},
    "input_schema": {"type": "object"},
    "output_schema": {"type": "object"},
    "policy": {"type": "object"},
    "version": {"type": "string", "default": "v1"}
  }
}
```

### 17.4 Task & Step
```json
{
  "$id": "task_v1",
  "type": "object",
  "required": ["id", "goal", "status"],
  "properties": {
    "id": {"type": "string"},
    "agent_id": {"type": "string"},
    "session_id": {"type": "string"},
    "goal": {"type": "string"},
    "inputs": {"type": "object"},
    "status": {"enum": ["PENDING", "RUNNING", "NEED_APPROVAL", "PAUSED", "DONE", "FAILED"]},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

```json
{
  "$id": "task_step_v1",
  "type": "object",
  "required": ["id", "task_id", "type", "status"],
  "properties": {
    "id": {"type": "string"},
    "task_id": {"type": "string"},
    "type": {"enum": ["plan", "tool_call", "reflection", "message", "subtask"]},
    "payload": {"type": "object"},
    "status": {"enum": ["PENDING", "RUNNING", "WAITING", "DONE", "FAILED"]},
    "started_at": {"type": "string", "format": "date-time"},
    "ended_at": {"type": "string", "format": "date-time"}
  }
}
```

### 17.5 Policy Decision
```json
{
  "$id": "policy_decision_v1",
  "type": "object",
  "required": ["decision"],
  "properties": {
    "decision": {"enum": ["ALLOW", "DENY", "NEED_APPROVAL"]},
    "reason": {"type": "string"},
    "approval_token": {"type": "string"},
    "expires_at": {"type": "string", "format": "date-time"}
  }
}
```

---

## 18) Task State Machine (Draft)
```
[PENDING] → (scheduler picks) → [RUNNING]
  └─ error → [FAILED]
[RUNNING] → (policy says NEED_APPROVAL) → [NEED_APPROVAL]
[NEED_APPROVAL] → (approve) → [RUNNING]
[NEED_APPROVAL] → (deny/timeout) → [FAILED]
[RUNNING] → (all steps done) → [DONE]
```

Event penting:
- `task.created`, `task.started`, `task.step.started`, `policy.decision`, `cap.exec`, `cap.result`, `task.step.completed`, `task.completed`, `task.failed`.

---

## 19) Event Topics (Message Bus) – Minimal Viable Set
- `agent.created`
- `task.created`
- `task.updated`
- `policy.decision`
- `cap.exec`
- `cap.result`
- `rag.ingest`
- `alert.resource`

> Konvensi payload: `{ "type": "<topic>", "timestamp": ISO8601, "payload": { ... } }`

---

## 20) Web Admin Gating (OTT Flow)
1. Desktop minta **OTT**: `POST /api/ott` → `{ token, expires_at, device_id }`.
2. Desktop buka browser ke: `https://platform/admin?ott=...`.
3. API verifikasi: token valid + device match + belum expired.
4. Setelah valid, server set **session** untuk Admin; token hangus (one-time).
5. Opsi tambahan: binding ke local IP/subnet & mTLS.

---

## 21) Versioning & Compatibility Guidelines
- Setiap schema punya field `version`.
- Backward-compatible: tambah field opsional.
- Breaking change: buat `v2` berdampingan, migrasi bertahap.
- Endpoint juga *versioned*: `/api/v1/...`.

---

## 22) ADR (Architecture Decision Records) – Daftar Awal
- **ADR-001**: Modular Monolith with Hexagonal Ports/Adapters, Message Bus Ready.
- **ADR-002**: JSON Schema for Capabilities & Tool-Calling.
- **ADR-003**: Policy Engine requires ALLOW/DENY/NEED_APPROVAL tri-state.
- **ADR-004**: Web Admin access gated via Desktop-issued OTT (short-lived).
- **ADR-005**: Event Topics canonical list & event-sourcing for Task state.

---

## 23) Next Artifacts (kalau disetujui)
- OpenAPI sketch untuk `/agents`, `/tasks`, `/capabilities`, `/rag`, `/events`.
- Diagram sequence: *Task with approval*, *Blueprint→App pipeline*.
- Capability SDK spec (decorator + auto-registry + policy metadata).

================================================================

# Versi 2

# Platform Agent AI — Arsitektur & Flow (Draft v1)

> Target: satu **wadah platform** untuk mendaftarkan berbagai **Agent AI** (berbagai framework), mengatur role, orkestrasi, eksekusi kemampuan OS multi-plat, dan tetap **selalu hidup** via Desktop Router + Web Admin.

---

## 0) Prinsip Desain

* **Modular & plug-in**: tiap domain (Agents, Capabilities, RAG, Orchestrator, Evaluator, UI) bisa dikembangkan/ditukar tanpa pecah sistem.
* **Event-driven** + **Command/Query**: state lewat event bus; eksekusi via command RPC atau job queue.
* **Secure-by-default**: permission gating, sandbox, audit trail.
* **Polyglot-friendly**: adapter untuk AutoGen, LangChain, CrewAI, Agent-S, dll.
* **Observability**: trace, log, metric, replayable events.

---

## 1) High-level Arsitektur

```
                       ┌────────────────────────────────────────────────┐
                       │                  Web Admin UI                  │
                       │ (Agent Registry, Roles, Datasets, Policies)    │
                       └───────────────▲─────────────────┬──────────────┘
                                       │ REST/GraphQL    │ WS (live)
                                       │                 │
        ┌───────────────────────────────┴─────────────────▼──────────────────────────────┐
        │                               Platform API (FastAPI)                           │
        │  - Identity & Auth  - Agent Registry  - Policy/Permissions  - Audit/Events    │
        │  - Orchestrator API - Capability API  - RAG API            - Job API          │
        └───────────────▲───────────┬───────────────▲───────────────┬──────────▲────────┘
                        │           │               │               │          │
                        │ gRPC/HTTP │               │               │          │
                        │           │               │               │          │
           ┌────────────┴───┐   ┌──┴─────────┐  ┌──┴────────┐   ┌──┴─────────┐ │
           │ Orchestrator   │   │ Capabilities│  │   RAG     │   │  Evaluator │ │
           │ (Planner/Exec) │   │  (OS/API)   │  │ (Index/Q) │   │ (Critic/QA)│ │
           └───────▲────────┘   └────▲────────┘  └────▲──────┘   └────▲───────┘ │
                   │                │              │               │            │
                   │ Events/Jobs    │ Local Daemon │ Vector DB     │ Scores     │
                   │                │  Sandbox     │ + Storage     │ Feedback   │
                   │                │              │               │            │
           ┌───────┴────────┐   ┌──┴──────────┐  ┌──┴─────────┐   └────────────┘
           │ Agent Adapters │   │ OS Daemons  │  │ Indexer    │
           │ (AutoGen,…)    │   │ (Win/Linux/ │  │ Ingestor    │
           │                │   │  macOS)     │  │ Retriever   │
           └───────▲────────┘   └────▲────────┘  └────▲────────┘
                   │                 │                │
                   │                 │                │
         ┌─────────┴──────────┐      │       ┌────────┴──────────┐
         │ Model Providers    │      │       │  Storage & Data   │
         │ (FT Models, OpenAI │      │       │  (Postgres, MinIO,│
         │  Local LLM, vLLM,  │      │       │  Redis, VectorDB) │
         │  Ollama, Triton)   │      │       └───────────────────┘
         └────────────────────┘      │
                                     │
                          ┌───────────▼───────────┐
                          │ Desktop Router (Tray) │
                          │  - Always-on Agent    │
                          │  - Local WS/Status    │
                          │  - Human-in-the-loop  │
                          └───────────────────────┘
```

---

## 2) Komponen & Tanggung Jawab

### 2.1 Platform API (FastAPI)

* **AuthN/AuthZ**: JWT/OAuth2, Role/Scope per agent & capability.
* **Agent Registry**: CRUD agen, role, model backend, adapter framework.
* **Policy/Permissions**: rule yang mengontrol akses capability (prompt → action → approval), per OS/host.
* **Orchestrator API**: submit task, plan, track state, events.
* **Capability API**: daftar fungsi (read/write file, shell, app launch, email, DB).
* **RAG API**: upload, index, search, dataset management.
* **Events**: WS/Server-Sent Events untuk UI; publish ke message bus.

### 2.2 Orchestrator

* **Planner/Router**: mem-breakdown goal jadi steps, memilih agent & tools.
* **Scheduler**: mapping step → worker/adapter (queue-based).
* **State Machine**: task lifecycle (PENDING → RUNNING → NEED_APPROVAL → … → DONE/FAILED).
* **Memory**: episodic/task memory; inter-agent context.

### 2.3 Agent Adapters (Plugin)

* Adapter untuk **AutoGen, LangChain, CrewAI, Agent-S, CUA, Agentic Browser**.
* Abstraksi unified: `think()`, `act(tools=[])`, `observe()`, `reflect()`.
* JSON-Schema function calling interop.

### 2.4 Capabilities Layer

* **Catalog** kemampuan (OS & external API) -> definisi schema, safety, platform support.
* **Execution** via **Local Capability Daemon** (per OS) + sandbox:

  * Windows: service/agent (Py + PowerShell).
  * Linux/macOS: daemon (systemd/launchd) + namespace/cgroups.
* **Policy Engine** (OPA/Rego/oso) untuk approve/deny/require-human.
* **Audit**: setiap aksi tercatat (who/what/when/why).

### 2.5 RAG Layer

* **Ingestor** (connectors: folder, web, email, DB, Git) → **Preprocessor** (split, chunk, PII mask) → **Indexer** (Vector DB: Qdrant/Weaviate/PGVector) → **Retriever** (hybrid lexical+vector) → **Re-ranker**.
* **Dataset Manager** untuk fine-tune & eval.
* **Cache**: embedding cache, doc cache (Redis/SQLite disk).

### 2.6 Evaluator/Critic

* Menilai hasil agent: **quality, safety, cost, latency**.
* Metode: self-critique LLM, pairwise debate, rules engine.
* Output skor → feedback loop ke Orchestrator (RLHF-ish offline).

### 2.7 Desktop Router (Always-on)

* Status system, event pop-up, **human-in-the-loop approvals** (toast/modal).
* Agent Router resident yang bisa menerima task dari Platform API, cache cred lokal, offline-mode fallback.

---

## 3) Alur Kunci (Sequence)

### 3.1 Registrasi Agent & Model (via Web Admin)

1. Admin buat **Model Provider** (OpenAI/local vLLM/Ollama).
2. Admin buat **Agent**: pilih `Adapter` (LangChain/AutoGen), set **Role**, tools, policy.
3. Platform menyimpan ke Postgres + emit `agent.created`.
4. Orchestrator cache definisi & warm-up (opsional preload model).

### 3.2 Eksekusi Task dengan Human Approval

1. User submit task → Orchestrator plan steps.
2. Step butuh capability `file.write` → Policy Engine → `NEED_APPROVAL`.
3. Desktop Router/WA notifikasi → user approve.
4. Capability Daemon jalankan aksi di sandbox, hasil → EventBus → Orchestrator.
5. Orchestrator lanjutkan plan → selesai → notify & audit.

### 3.3 Inter-Agent Collaboration (Debate/Team)

1. Orchestrator buat **session** berisi N agents (writer, tool-user, critic).
2. Iterasi: propose → critique → revise (bounded steps / convergence rule).
3. Evaluator beri skor; pilih best candidate, publish result.

### 3.4 RAG Query Flow

1. Query → Retriever (hybrid) → Context pack → LLM call.
2. Evaluator cek hallucination dengan **Attribution** (cite source).
3. Cache jawaban + feedback untuk active learning.

---

## 4) Message Bus & Storage

* **Bus**: Redis Streams / NATS / RabbitMQ. Topik contoh:

  * `agent.created`, `task.created`, `task.updated`, `policy.decision`, `cap.exec`, `cap.result`, `rag.ingest`, `alert.resource`.
* **DB**: Postgres (core), Redis (cache/queue), MinIO/S3 (artifact), VectorDB (Qdrant/Weaviate/PGVector).
* **Logs/Trace**: OpenTelemetry → Tempo/Jaeger; metrics → Prometheus/Grafana.

---

## 5) API & Kontrak (Sketch)

### 5.1 Agent Registry

* `POST /api/agents` `{name, adapter, role, tools[], model_ref, config}`
* `GET /api/agents/:id`

### 5.2 Task

* `POST /api/tasks` `{goal, inputs, constraints, agent_id?}` → returns `{task_id}`
* `GET /api/tasks/:id` status & logs
* `WS /ws/events` broadcast updates

### 5.3 Capability Exec

* `POST /api/cap/prepare` `{capability, args}` → decision `{ALLOW|DENY|NEED_APPROVAL}`
* `POST /api/cap/confirm` `{token, allow}`

### 5.4 RAG

* `POST /api/rag/datasets` / `POST /api/rag/ingest` / `POST /api/rag/query`

> Semua input/outputs dibungkus **JSON Schema** untuk tool-calling konsisten.

---

## 6) Security & Sandbox

* **Secrets** via Vault (or Doppler/Env) → never store in plain text.
* **Policy Engine** (OPA/Rego/oso), rules contoh:

  * `file.write` hanya ke folder whitelisted.
  * `shell.exec` butuh **human approval** jika mengandung `rm`, `curl|wget` ke internet.
* **Sandbox**: Docker container per job/tool bila memungkinkan; untuk OS actions gunakan **Least-Privilege Daemon**.
* **Audit**: semua action + prompt + decision tersimpan immutable (WORM bucket).

---

## 7) Deployment Topology

### 7.1 Dev (Local)

* Docker Compose: Postgres, Redis, MinIO, VectorDB, Platform API, Desktop Router lokal.

### 7.2 Edge (Laptop/PC)

* Desktop Router + Capability Daemon lokal, connect ke Platform API remote.

### 7.3 Prod (K8s)

* Helm charts: platform-api, orchestrator, workers (adapters), rag, evaluator, message bus, db, storage.

---

## 8) Struktur Proyek (Monorepo)

```
platform/
├─ apps/
│  ├─ api/                    # FastAPI (auth, registry, cap, rag, tasks)
│  ├─ desktop/                # PySide6 Router (tray, UI)
│  └─ workers/
│     ├─ orchestrator/        # planner, scheduler, state machine
│     ├─ capabilities/        # local daemons + sandbox exec
│     ├─ rag/                 # ingestor, indexer, retriever
│     ├─ adapters/            # AutoGen, LangChain, CrewAI, Agent-S, CUA
│     └─ evaluator/           # quality/safety scoring
├─ packages/
│  ├─ sdk-py/                 # Python SDK (bridge, schemas)
│  ├─ sdk-js/                 # Web Admin client SDK
│  └─ common/                 # shared: schemas, utils, logging
├─ infra/
│  ├─ docker/                 # compose files
│  ├─ helm/                   # charts
│  └─ terraform/              # optional cloud infra
├─ docs/                      # specs, ADRs, diagrams
└─ tests/
```

**Mapping kode sekarang → target:**

* `bridge.py` → `packages/sdk-py/bridge.py`
* `run_desktop.py`, `tray.py`, `tray_notifier.py` → `apps/desktop/`
* `main.py`, `router.py`, `server.py`, `event_hub.py` → `apps/api/`
* `threshold_agent.py` → `apps/workers/orchestrator/agents/threshold_agent.py`
* `logging_utils.py`, `events.py` → `packages/common/`

---

## 9) Skema Data Minimal (ERD singkat)

* **models**(id, name, provider, endpoint, params, created_at)
* **agents**(id, name, adapter, role, model_id, config_json, created_at)
* **tools**(id, name, schema_json, platform, risk_level)
* **agent_tools**(agent_id, tool_id)
* **tasks**(id, agent_id, goal, inputs_json, status, created_at)
* **task_steps**(id, task_id, type, payload_json, status, started_at, ended_at)
* **policies**(id, effect, when_json, created_at)
* **audits**(id, who, what, payload_json, created_at)

---

## 10) Observability

* **Trace**: OpenTelemetry (auto-instrument FastAPI, httpx, ai libs).
* **Metrics**: Prometheus (latency per adapter, success ratio per tool).
* **Logs**: Loguru → Loki; view di Grafana.
* **Replay**: simpan events → bisa replay untuk debug.

---

## 11) Roadmap Bertahap (Pragmatic)

**Phase 1 – Core & Desktop (2–3 minggu)**

* Refactor ke struktur monorepo kecil (section 8).
* Agent Registry + Task API (minimal).
* Desktop Router: list agents, submit task sederhana, approval modal, tray notif.
* Capability Daemon: `file.read`, `file.write`, `shell.exec (safe)` + Policy minimal.

**Phase 2 – RAG & Adapters (3–4 minggu)**

* RAG pipeline (upload, index, query) + Vector DB.
* Adapter pertama (LangChain/AutoGen), unified tool-calling.
* Orchestrator basic (sequential planner) + job queue Redis.

**Phase 3 – Orchestration & Evaluator (4–6 minggu)**

* Multi-agent session (writer/tool-user/critic).
* Evaluator & feedback scoring.
* Policy engine mature (OPA) + audit WORM.

**Phase 4 – Hardening & Prod**

* Sandbox dockerized per job, secrets management, SSO, telemetry full.

---

## 12) Rekomendasi Teknis

* **Bus/Queue**: Redis Streams/NATS.
* **Vector DB**: Qdrant (simpel, cepat) atau PGVector (1 DB saja).
* **Storage**: MinIO (on-prem) + presigned URLs.
* **Adapters**: pisah proses (isolasi dependency heavy).
* **Schema**: Pydantic JSON Schema untuk tool-calling.
* **Policy**: OPA (Rego) untuk rule fleksibel.
* **Daemon OS**: komunikasi gRPC (streaming log), signed commands.

---

## 13) Contoh Kontrak Capability (Schema)

```json
{
  "name": "file.write",
  "description": "Write text to a file within allowed workspace.",
  "input_schema": {
    "type": "object",
    "properties": {
      "path": {"type": "string"},
      "content": {"type": "string"}
    },
    "required": ["path", "content"]
  },
  "policy": {"needs_approval": true, "allowed_roots": ["~/workspace"]}
}
```

---

## 14) "Minimum Refactor" dari kode sekarang

* Tambah **/ping** di API untuk tray polling (formalize).
* Pindah **AgentBridge** ke `sdk-py` + tambahkan method `tasks.create`, `tasks.status`.
* `server.py` dan `router.py` digabung jadi `apps/api/main.py` dengan **routers modular** (`/agents`, `/tasks`, `/capabilities`, `/events`).
* `event_hub`: tambah integrasi message bus (Redis) + tetap serve WS untuk UI.
* `run_desktop.py`: pecah ke `ui/` (widget), `services/` (bridge/ws), `main.py` (entry).

---

## 15) Open Questions (buat diskusi lanjutan)

* Approval UX: semua lewat Desktop Router atau juga Web Admin?
* Offline-first: task antri lokal lalu sync ke server saat online?
* Secrets & credentials untuk tools (email/DB): simpan lokal vs server?
* Prioritas framework adapters pertama (LangChain/AutoGen/CrewAI)?
* Pilihan message bus final (Redis vs NATS) dan vector DB (Qdrant vs PGVector)?

---

## 16) Checklist Next Steps (Actionable)

* [ ] Inisialisasi monorepo + modul `apps/api`, `apps/desktop`, `packages/common`, `packages/sdk-py`.
* [ ] Buat **schemas** (Agent, Task, Capability) + OpenAPI.
* [ ] Implement **Task API** + state machine sederhana.
* [ ] Capability Daemon (local) + 3 tools: `file.read/write`, `shell.exec(safe)`.
* [ ] Desktop: modal approval + notifikasi event dari WS.
* [ ] RAG minimal: upload→chunk→embed→query (Qdrant/PGVector).
* [ ] Adapter pertama (LangChain) + contoh agent role.
* [ ] Observability basic: OTEL + Prometheus.

---

> Draft ini dimaksudkan sebagai peta jalan arsitektur. Kita bisa iterasi per bagian (misal mulai dari Task API + Capability Daemon) lalu lanjut ke RAG dan Adapters.

---

## 17) Core Contracts (JSON Schema – draft)

> Kontrak ini *implementation-agnostic* dan bisa dipakai baik di modular monolith maupun setelah dipecah microservices. Versi awal **v1**.

### 17.1 ModelProvider

```json
{
  "$id": "model_provider_v1",
  "type": "object",
  "required": ["id", "name", "type"],
  "properties": {
    "id": {"type": "string"},
    "name": {"type": "string"},
    "type": {"enum": ["openai", "ollama", "vllm", "triton", "hf", "custom"]},
    "endpoint": {"type": "string"},
    "params": {"type": "object"},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

### 17.2 Agent

```json
{
  "$id": "agent_v1",
  "type": "object",
  "required": ["id", "name", "adapter", "role"],
  "properties": {
    "id": {"type": "string"},
    "name": {"type": "string"},
    "adapter": {"enum": ["autogen", "langchain", "crewai", "agent_s", "cua", "agentic_browser"]},
    "role": {"type": "string"},
    "model_ref": {"type": "string"},
    "tools": {"type": "array", "items": {"type": "string"}},
    "config": {"type": "object"},
    "version": {"type": "string", "default": "v1"},
    "enabled": {"type": "boolean", "default": true},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

### 17.3 Capability (Tool)

```json
{
  "$id": "capability_v1",
  "type": "object",
  "required": ["name", "input_schema", "output_schema"],
  "properties": {
    "name": {"type": "string"},
    "description": {"type": "string"},
    "platforms": {"type": "array", "items": {"enum": ["windows", "linux", "macos", "any"]}},
    "risk_level": {"enum": ["low", "medium", "high"]},
    "input_schema": {"type": "object"},
    "output_schema": {"type": "object"},
    "policy": {"type": "object"},
    "version": {"type": "string", "default": "v1"}
  }
}
```

### 17.4 Task & Step

```json
{
  "$id": "task_v1",
  "type": "object",
  "required": ["id", "goal", "status"],
  "properties": {
    "id": {"type": "string"},
    "agent_id": {"type": "string"},
    "session_id": {"type": "string"},
    "goal": {"type": "string"},
    "inputs": {"type": "object"},
    "status": {"enum": ["PENDING", "RUNNING", "NEED_APPROVAL", "PAUSED", "DONE", "FAILED"]},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

```json
{
  "$id": "task_step_v1",
  "type": "object",
  "required": ["id", "task_id", "type", "status"],
  "properties": {
    "id": {"type": "string"},
    "task_id": {"type": "string"},
    "type": {"enum": ["plan", "tool_call", "reflection", "message", "subtask"]},
    "payload": {"type": "object"},
    "status": {"enum": ["PENDING", "RUNNING", "WAITING", "DONE", "FAILED"]},
    "started_at": {"type": "string", "format": "date-time"},
    "ended_at": {"type": "string", "format": "date-time"}
  }
}
```

### 17.5 Policy Decision

```json
{
  "$id": "policy_decision_v1",
  "type": "object",
  "required": ["decision"],
  "properties": {
    "decision": {"enum": ["ALLOW", "DENY", "NEED_APPROVAL"]},
    "reason": {"type": "string"},
    "approval_token": {"type": "string"},
    "expires_at": {"type": "string", "format": "date-time"}
  }
}
```

---

## 18) Task State Machine (Draft)

```
[PENDING] → (scheduler picks) → [RUNNING]
  └─ error → [FAILED]
[RUNNING] → (policy says NEED_APPROVAL) → [NEED_APPROVAL]
[NEED_APPROVAL] → (approve) → [RUNNING]
[NEED_APPROVAL] → (deny/timeout) → [FAILED]
[RUNNING] → (all steps done) → [DONE]
```

Event penting:

* `task.created`, `task.started`, `task.step.started`, `policy.decision`, `cap.exec`, `cap.result`, `task.step.completed`, `task.completed`, `task.failed`.

---

## 19) Event Topics (Message Bus) – Minimal Viable Set

* `agent.created`
* `task.created`
* `task.updated`
* `policy.decision`
* `cap.exec`
* `cap.result`
* `rag.ingest`
* `alert.resource`

> Konvensi payload: `{ "type": "<topic>", "timestamp": ISO8601, "payload": { ... } }`

---

## 20) Web Admin Gating (OTT Flow)

1. Desktop minta **OTT**: `POST /api/ott` → `{ token, expires_at, device_id }`.
2. Desktop buka browser ke: `https://platform/admin?ott=...`.
3. API verifikasi: token valid + device match + belum expired.
4. Setelah valid, server set **session** untuk Admin; token hangus (one-time).
5. Opsi tambahan: binding ke local IP/subnet & mTLS.

---

## 21) Versioning & Compatibility Guidelines

* Setiap schema punya field `version`.
* Backward-compatible: tambah field opsional.
* Breaking change: buat `v2` berdampingan, migrasi bertahap.
* Endpoint juga *versioned*: `/api/v1/...`.

---

## 22) ADR (Architecture Decision Records) – Daftar Awal

* **ADR-001**: Modular Monolith with Hexagonal Ports/Adapters, Message Bus Ready.
* **ADR-002**: JSON Schema for Capabilities & Tool-Calling.
* **ADR-003**: Policy Engine requires ALLOW/DENY/NEED_APPROVAL tri-state.
* **ADR-004**: Web Admin access gated via Desktop-issued OTT (short-lived).
* **ADR-005**: Event Topics canonical list & event-sourcing for Task state.

---

## 23) Next Artifacts (kalau disetujui)

* OpenAPI sketch untuk `/agents`, `/tasks`, `/capabilities`, `/rag`, `/events`.
* Diagram sequence: *Task with approval*, *Blueprint→App pipeline*.
* Capability SDK spec (decorator + auto-registry + policy metadata).

---

## 24) OpenAPI Sketch (v1)

> Ringkasan YAML untuk endpoint inti; fokus pada kontrak & alur. (Bisa diekstrak jadi `apps/api/openapi.yaml`.)

```yaml
openapi: 3.0.3
info:
  title: Agent Platform API
  version: 1.0.0
servers:
  - url: https://api.example.com
  - url: http://localhost:8001
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Agent: { $ref: '#/components/schemas/_Agent' }
    Task:  { $ref: '#/components/schemas/_Task' }
    TaskStep: { $ref: '#/components/schemas/_TaskStep' }
    Capability: { $ref: '#/components/schemas/_Capability' }
    PolicyDecision: { $ref: '#/components/schemas/_PolicyDecision' }
    ModelProvider: { $ref: '#/components/schemas/_ModelProvider' }

    _Agent:
      type: object
      required: [id, name, adapter, role]
      properties:
        id: { type: string }
        name: { type: string }
        adapter: { type: string, enum: [autogen, langchain, crewai, agent_s, cua, agentic_browser] }
        role: { type: string }
        model_ref: { type: string }
        tools: { type: array, items: { type: string } }
        config: { type: object }
        version: { type: string, default: v1 }
        enabled: { type: boolean, default: true }
        created_at: { type: string, format: date-time }

    _Task:
      type: object
      required: [id, goal, status]
      properties:
        id: { type: string }
        agent_id: { type: string }
        session_id: { type: string }
        goal: { type: string }
        inputs: { type: object }
        status: { type: string, enum: [PENDING, RUNNING, NEED_APPROVAL, PAUSED, DONE, FAILED] }
        created_at: { type: string, format: date-time }

    _TaskStep:
      type: object
      required: [id, task_id, type, status]
      properties:
        id: { type: string }
        task_id: { type: string }
        type: { type: string, enum: [plan, tool_call, reflection, message, subtask] }
        payload: { type: object }
        status: { type: string, enum: [PENDING, RUNNING, WAITING, DONE, FAILED] }
        started_at: { type: string, format: date-time }
        ended_at: { type: string, format: date-time }

    _Capability:
      type: object
      required: [name, input_schema, output_schema]
      properties:
        name: { type: string }
        description: { type: string }
        platforms: { type: array, items: { type: string, enum: [windows, linux, macos, any] } }
        risk_level: { type: string, enum: [low, medium, high] }
        input_schema: { type: object }
        output_schema: { type: object }
        policy: { type: object }
        version: { type: string, default: v1 }

    _PolicyDecision:
      type: object
      required: [decision]
      properties:
        decision: { type: string, enum: [ALLOW, DENY, NEED_APPROVAL] }
        reason: { type: string }
        approval_token: { type: string }
        expires_at: { type: string, format: date-time }

    _ModelProvider:
      type: object
      required: [id, name, type]
      properties:
        id: { type: string }
        name: { type: string }
        type: { type: string, enum: [openai, ollama, vllm, triton, hf, custom] }
        endpoint: { type: string }
        params: { type: object }
        created_at: { type: string, format: date-time }

paths:
  /api/v1/ping:
    get:
      summary: Health check
      responses:
        '200': { description: OK }

  /api/v1/ott:
    post:
      summary: Issue one-time token for gated Web Admin
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                device_id: { type: string }
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  token: { type: string }
                  expires_at: { type: string, format: date-time }
                  device_id: { type: string }

  /api/v1/model-providers:
    get:
      summary: List model providers
      responses:
        '200': { description: OK }
    post:
      summary: Create model provider
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ModelProvider' } } }
      responses:
        '201': { description: Created }

  /api/v1/agents:
    get:
      summary: List agents
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items: { $ref: '#/components/schemas/Agent' }
    post:
      summary: Create agent
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/Agent' }
      responses:
        '201': { description: Created }

  /api/v1/agents/{id}:
    get:
      summary: Get agent by id
      parameters: [ { name: id, in: path, required: true, schema: { type: string } } ]
      responses:
        '200': { description: OK, content: { application/json: { schema: { $ref: '#/components/schemas/Agent' } } } }
    patch:
      summary: Update agent (partial)
      parameters: [ { name: id, in: path, required: true, schema: { type: string } } ]
      requestBody:
        required: true
        content:
          application/json:
            schema: { type: object }
      responses:
        '200': { description: Updated }

  /api/v1/capabilities:
    get:
      summary: List capability catalog
      responses:
        '200': { description: OK }
    post:
      summary: Register capability (admin)
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/Capability' } } }
      responses:
        '201': { description: Created }

  /api/v1/capabilities/prepare:
    post:
      summary: Policy decision for a capability call
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                capability: { type: string }
                args: { type: object }
      responses:
        '200': { description: Decision, content: { application/json: { schema: { $ref: '#/components/schemas/PolicyDecision' } } } }

  /api/v1/capabilities/confirm:
    post:
      summary: Confirm or deny a pending capability execution
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                approval_token: { type: string }
                allow: { type: boolean }
      responses:
        '200': { description: OK }

  /api/v1/tasks:
    post:
      summary: Create task
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                goal: { type: string }
                inputs: { type: object }
                agent_id: { type: string }
      responses:
        '201':
          description: Created
          content:
            application/json:
              schema:
                type: object
                properties:
                  task_id: { type: string }
    get:
      summary: List tasks
      responses:
        '200': { description: OK }

  /api/v1/tasks/{id}:
    get:
      summary: Get task status
      parameters: [ { name: id, in: path, required: true, schema: { type: string } } ]
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Task' }

  /api/v1/events:
    get:
      summary: Server-Sent Events (alt to WS)
      responses: { '200': { description: stream } }

  /ws/events:
    get:
      summary: WebSocket events
      responses: { '101': { description: Switching Protocols } }
```

---

## 25) Sequence Diagrams (Mermaid)

> Draf visual alur utama; bisa diekspor ke docs.

### 25.1 Task with Human Approval

```mermaid
sequenceDiagram
  autonumber
  participant Web as Web Admin
  participant API as Platform API
  participant Orc as Orchestrator
  participant Pol as Policy Engine
  participant Desk as Desktop Router
  participant Cap as Capability Runner

  Web->>API: POST /tasks {goal, agent_id}
  API->>Orc: task.created
  Orc-->>API: ack {task_id}
  API-->>Web: 201 {task_id}
  Orc->>Pol: evaluate(cap=file.write, args)
  Pol-->>Orc: NEED_APPROVAL {approval_token}
  Orc->>API: task.updated {status: NEED_APPROVAL}
  API-->>Desk: WS event NEED_APPROVAL {approval_token}
  Desk->>API: POST /capabilities/confirm {approval_token, allow:true}
  API->>Orc: policy.decision {ALLOW}
  Orc->>Cap: exec file.write(args)
  Cap-->>Orc: result OK
  Orc->>API: task.updated {status: DONE}
  API-->>Web: WS event task DONE
```

### 25.2 Blueprint → App (FSD Pipeline)

```mermaid
sequenceDiagram
  autonumber
  participant BP as Blueprint App
  participant API as Platform API
  participant Orc as Orchestrator
  participant Doc as Doc Agent
  participant Gen as Codegen Agent
  participant Tst as Tester Agent
  participant Scr as Scrum Agent

  BP->>API: Upload blueprint docs
  API->>Orc: task.created (pipeline=blueprint)
  Orc->>Doc: parse+structure (FSD JSON)
  Doc-->>Orc: FSD JSON
  Orc->>Gen: scaffold + generate code
  Gen-->>Orc: repo/artifacts
  Orc->>Tst: run tests (from FSD)
  Tst-->>Orc: test report
  Orc->>Scr: validate checklist vs FSD
  Scr-->>Orc: status (pass/fail + issues)
  alt Not pass
    Orc->>Gen: fix issues
    loop until pass or max-iter
      Gen-->>Orc: patch
      Orc->>Tst: re-run tests
      Tst-->>Orc: report
      Orc->>Scr: re-validate
      Scr-->>Orc: status
    end
  end
  Orc-->>API: task.completed + artifacts links
```

---

## 26) Capability SDK Spec (Draft)

```python
# packages/sdk-py/capability.py
from typing import Callable, Dict, Any

REGISTRY = {}

class Capability:
    def __init__(self, name: str, input_schema: dict, output_schema: dict,
                 risk_level: str = "low", platforms=("any",), policy: dict | None = None,
                 version: str = "v1"):
        self.name = name
        self.input_schema = input_schema
        self.output_schema = output_schema
        self.risk_level = risk_level
        self.platforms = platforms
        self.policy = policy or {}
        self.version = version

    def __call__(self, fn: Callable[[Dict[str, Any]], Dict[str, Any]]):
        REGISTRY[self.name] = {
            "schema": {
                "name": self.name,
                "input_schema": self.input_schema,
                "output_schema": self.output_schema,
                "risk_level": self.risk_level,
                "platforms": self.platforms,
                "policy": self.policy,
                "version": self.version,
            },
            "handler": fn,
        }
        return fn

# Example plugin: msword.type
msword_type = Capability(
    name="msword.type",
    input_schema={
        "type": "object",
        "properties": {"text": {"type": "string"}, "doc_path": {"type": "string"}},
        "required": ["text"]
    },
    output_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
    risk_level="medium",
    platforms=("windows",),
    policy={"needs_approval": true}
)

@msword_type
def msword_type_handler(args: dict) -> dict:
    # Implementasi per OS adapter, contoh Windows COM via pywin32
    # ...
    return {"ok": True}
```

---

> Dengan ini, kita punya blueprint kontrak API, diagram alur, dan draft Capability SDK. Kalau sudah oke, next gue siapin **OpenAPI yang lebih lengkap** (response bodies, error model) dan **mapping modul** ke folder `apps/` & `packages/` biar siap dieksekusi saat masuk fase implementasi.

---

## 24) OpenAPI v1 – Sketch (YAML)

> *Catatan:* Ini adalah sketsa; field `components/schemas` direferensikan dari **Core Contracts v1** (Section 17). Implementasi nyata bisa di-export otomatis dari Pydantic models.

```yaml
openapi: 3.0.3
info:
  title: Agent Platform API
  version: 1.0.0
servers:
  - url: https://platform.local/api/v1
  - url: http://localhost:8001/api/v1

paths:
  /agents:
    get:
      summary: List agents
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      $ref: '#/components/schemas/Agent'
    post:
      summary: Create agent
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Agent'
      responses:
        '201': { description: Created }

  /agents/{id}:
    get:
      summary: Get agent by id
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Agent'
    patch:
      summary: Update agent (partial)
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      requestBody:
        content:
          application/json:
            schema: { type: object }
      responses:
        '200': { description: Updated }

  /tasks:
    post:
      summary: Create task
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                goal: { type: string }
                agent_id: { type: string }
                inputs: { type: object }
              required: [goal]
      responses:
        '202':
          description: Accepted
          content:
            application/json:
              schema:
                type: object
                properties:
                  task_id: { type: string }

    get:
      summary: List tasks (filterable)
      parameters:
        - name: status
          in: query
          schema: { type: string }
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items: { $ref: '#/components/schemas/Task' }

  /tasks/{id}:
    get:
      summary: Get task status
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Task' }

  /tasks/{id}/steps:
    get:
      summary: Get task steps
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items: { $ref: '#/components/schemas/TaskStep' }

  /policy/prepare:
    post:
      summary: Evaluate capability execution
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                capability: { type: string }
                args: { type: object }
              required: [capability]
      responses:
        '200':
          description: Decision
          content:
            application/json:
              schema: { $ref: '#/components/schemas/PolicyDecision' }

  /policy/confirm:
    post:
      summary: Confirm approval decision
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                approval_token: { type: string }
                allow: { type: boolean }
              required: [approval_token, allow]
      responses:
        '200': { description: OK }

  /capabilities:
    get:
      summary: List capabilities
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items: { $ref: '#/components/schemas/Capability' }
    post:
      summary: Register capability (admin)
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/Capability' }
      responses:
        '201': { description: Created }

  /rag/datasets:
    post:
      summary: Create dataset
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                name: { type: string }
                description: { type: string }
      responses:
        '201': { description: Created }
    get:
      summary: List datasets
      responses:
        '200': { description: OK }

  /rag/ingest:
    post:
      summary: Ingest documents into a dataset
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                dataset_id: { type: string }
                sources: { type: array, items: { type: string } }
      responses:
        '202': { description: Accepted }

  /rag/query:
    post:
      summary: Query with RAG
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                dataset_id: { type: string }
                query: { type: string }
                top_k: { type: integer, default: 5 }
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  answer: { type: string }
                  citations:
                    type: array
                    items:
                      type: object
                      properties:
                        doc_id: { type: string }
                        score: { type: number }

  /events/subscribe:
    get:
      summary: Server-Sent Events (SSE) for task updates
      responses:
        '200': { description: stream }

  /ott:
    post:
      summary: Issue one-time token for Desktop-gated Web Admin
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                device_id: { type: string }
      responses:
        '201':
          description: Issued
          content:
            application/json:
              schema:
                type: object
                properties:
                  token: { type: string }
                  expires_at: { type: string, format: date-time }
                  device_id: { type: string }

components:
  schemas:
    Agent: { $ref: '#/x-schemas/agent_v1' }
    Task: { $ref: '#/x-schemas/task_v1' }
    TaskStep: { $ref: '#/x-schemas/task_step_v1' }
    Capability: { $ref: '#/x-schemas/capability_v1' }
    PolicyDecision: { $ref: '#/x-schemas/policy_decision_v1' }
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []

x-schemas:
  agent_v1: {}
  task_v1: {}
  task_step_v1: {}
  capability_v1: {}
  policy_decision_v1: {}
```

**Contoh Payload – Create Task**

```json
{
  "goal": "Ringkas dokumen PRD jadi 8 poin",
  "agent_id": "agent-doc-summarizer",
  "inputs": {
    "doc_url": "s3://bucket/prd.md"
  }
}
```

**Contoh Response – Policy Decision**

```json
{
  "decision": "NEED_APPROVAL",
  "reason": "shell.exec contains potentially dangerous patterns",
  "approval_token": "appr_01H...",
  "expires_at": "2025-09-30T04:20:00Z"
}
```

---

## 25) Sequence Diagrams (Mermaid)

### 25.1 Task with Human Approval

```mermaid
sequenceDiagram
  autonumber
  actor User
  participant Desktop as Desktop Router
  participant Web as Web Admin UI
  participant API as Platform API
  participant Orchestrator
  participant Policy as Policy Engine
  participant Cap as Capability Runner

  User->>Web: Submit Task (goal, agent)
  Web->>API: POST /tasks
  API->>Orchestrator: task.created
  Orchestrator->>Policy: prepare(capability, args)
  Policy-->>Orchestrator: NEED_APPROVAL (+approval_token)
  Orchestrator-->>API: task.updated (NEED_APPROVAL)
  API-->>Desktop: push event (WS/SSE)
  Desktop->>User: Show approval prompt
  User-->>Desktop: Approve
  Desktop->>API: POST /policy/confirm (approval_token, allow=true)
  API->>Orchestrator: policy.decision (approved)
  Orchestrator->>Cap: execute capability
  Cap-->>Orchestrator: result
  Orchestrator-->>API: task.updated (DONE)
  API-->>Web: update UI + audit record
```

### 25.2 Blueprint → App (FSD-driven)

```mermaid
sequenceDiagram
  autonumber
  actor PM as Product Owner
  participant DocApp as Blueprint/FSD App
  participant API as Platform API
  participant Orchestrator
  participant DocAgent as Doc Specialist Agent
  participant CodeAgent as Codegen Agent
  participant Tester as QA Agent
  participant Scrum as Scrum Agent

  PM->>DocApp: Upload/Edit FSD Document
  DocApp->>API: POST /tasks (goal: parse FSD)
  API->>Orchestrator: task.created
  Orchestrator->>DocAgent: plan/think (extract spec JSON)
  DocAgent-->>Orchestrator: spec.json
  Orchestrator->>CodeAgent: generate scaffold & modules
  CodeAgent->>API: request capabilities (file.write, shell.exec)
  API->>Orchestrator: policy flow (approve via Desktop)
  Orchestrator->>CodeAgent: proceed
  CodeAgent-->>Orchestrator: repo url / build artifact
  Orchestrator->>Tester: run tests from FSD checklist
  Tester-->>Orchestrator: test report
  Orchestrator->>Scrum: validate checklist coverage
  Scrum-->>Orchestrator: status OK/needs fixes
  Orchestrator-->>API: task.completed + artifacts + audit
```

### 25.3 OTT Gating Flow

```mermaid
sequenceDiagram
  autonumber
  participant Desktop
  participant API
  participant Browser

  Desktop->>API: POST /ott (device_id)
  API-->>Desktop: token + expires_at
  Desktop->>Browser: Open https://platform/admin?ott=TOKEN
  Browser->>API: GET /admin?ott=TOKEN
  API-->>Browser: Verify token + start session (cookie)
  API-->>Desktop: (optional) event: admin session started
```

---

## 26) Catatan Implementasi (Non-fungsional)

* **Idempotency** untuk endpoint POST penting (`Idempotency-Key`).
* **Pagination** standar (cursor/limit) untuk list endpoints.
* **Rate limit** pada capability berisiko.
* **Timeout & retry** policy untuk worker/adapters.
* **Artifact store** (MinIO/S3) + presigned URLs.
* **SSE** untuk kesederhanaan update; upgrade ke **WS** untuk kanal duplex.
* **Schema Registry** (opsional) untuk versioning JSON Schema.

---

## 27) Orchestrator State Diagram (Mermaid)

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: scheduler.pick
    RUNNING --> NEED_APPROVAL: policy=NEED_APPROVAL
    NEED_APPROVAL --> RUNNING: approval.allow
    NEED_APPROVAL --> FAILED: approval.deny | timeout
    RUNNING --> DONE: all steps success
    RUNNING --> FAILED: error/exception
    DONE --> [*]
    FAILED --> [*]
```

### Catatan

* Transisi selalu emit event: `task.updated`.
* Step granular: setiap tool_call juga punya state sendiri (`PENDING → RUNNING → DONE/FAILED`).

---

## 28) Policy Rules – Contoh

### 28.1 oso (Pythonic)

```python
allow(user, "exec", capability) if
  capability.name = "file.write" and
  capability.args.path.starts_with("/workspace").

allow(user, "exec", capability) if
  capability.name = "shell.exec" and
  not contains(capability.args.command, "rm -rf") and
  user.role = "admin".

deny(user, "exec", capability) if
  capability.name = "shell.exec" and
  contains(capability.args.command, "wget") and
  not user.require_approval.

require_approval(user, "exec", capability) if
  capability.name = "shell.exec" and
  contains(capability.args.command, "curl").
```

### 28.2 OPA (Rego)

```rego
package policy

allow {
  input.capability.name == "file.write"
  startswith(input.capability.args.path, "/workspace")
}

deny {
  input.capability.name == "shell.exec"
  contains(input.capability.args.command, "rm -rf")
}

need_approval {
  input.capability.name == "shell.exec"
  contains(input.capability.args.command, "curl")
}
```

> Engine bisa return tri-state: `ALLOW | DENY | NEED_APPROVAL`.

---

## 29) Skema Data (Postgres DDL – draft)

```sql
CREATE TABLE models (
  id UUID PRIMARY KEY,
  name TEXT NOT NULL,
  type TEXT NOT NULL,
  endpoint TEXT,
  params JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE agents (
  id UUID PRIMARY KEY,
  name TEXT NOT NULL,
  adapter TEXT NOT NULL,
  role TEXT,
  model_id UUID REFERENCES models(id),
  tools TEXT[],
  config JSONB,
  version TEXT DEFAULT 'v1',
  enabled BOOLEAN DEFAULT true,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE capabilities (
  name TEXT PRIMARY KEY,
  description TEXT,
  platforms TEXT[],
  risk_level TEXT,
  input_schema JSONB,
  output_schema JSONB,
  policy JSONB,
  version TEXT DEFAULT 'v1'
);

CREATE TABLE tasks (
  id UUID PRIMARY KEY,
  agent_id UUID REFERENCES agents(id),
  session_id UUID,
  goal TEXT,
  inputs JSONB,
  status TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE task_steps (
  id UUID PRIMARY KEY,
  task_id UUID REFERENCES tasks(id),
  type TEXT,
  payload JSONB,
  status TEXT,
  started_at TIMESTAMPTZ,
  ended_at TIMESTAMPTZ
);

CREATE TABLE policies (
  id UUID PRIMARY KEY,
  effect TEXT,
  when_json JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE audits (
  id UUID PRIMARY KEY,
  who TEXT,
  what TEXT,
  payload JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);
```

---

## 30) Next Iterasi

* [ ] Detailkan **Capability SDK API** (decorator, auto-registry).
* [ ] Tambah **Evaluator schema** (score, metrics, feedback).
* [ ] Tambah **RAG dataset DDL** + storage schema.
* [ ] Buat **Deployment topology diagram** (dev vs prod).

---

## 31) Capability SDK API (Draft)

Tujuan: mempermudah developer nambah fungsi/alat baru (capability) tanpa ngoprek core. Semua capability:

* Terdefinisi lewat **decorator**
* Otomatis daftar ke **Catalog** + generate JSON Schema (untuk API & Agents)
* Bisa punya metadata policy (risk, needs approval, allowed platforms)

### 31.1 Python Decorator

```python
from platform_sdk.capabilities import capability

@capability(
    name="file.write",
    description="Write text to a file",
    platforms=["windows", "linux", "macos"],
    risk_level="medium",
    policy={"needs_approval": True, "allowed_roots": ["/workspace"]},
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"}
        },
        "required": ["path", "content"]
    },
    output_schema={
        "type": "object",
        "properties": {"status": {"type": "string"}}
    }
)
def write_file(path: str, content: str) -> dict:
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return {"status": "ok"}
```

### 31.2 Registry Internals

* Decorator simpan metadata ke **CapabilityRegistry**.
* Saat startup, registry auto-generate JSON Schema untuk OpenAPI & AgentBridge.
* Metadata policy langsung sync ke Policy Engine.

### 31.3 API Exposure

`GET /capabilities` → return semua capability terdaftar dari registry.

### 31.4 Extending

Tambah modul baru cukup bikin file Python dengan fungsi + decorator → otomatis tersedia di:

* Web Admin (list capabilities)
* Agent runtime (tool-calling)
* Policy Engine (rules evaluasi)

---

## 32) Evaluator Schema (Draft)

> Untuk menilai kualitas hasil agent: quality, safety, cost, latency.

```json
{
  "$id": "evaluation_v1",
  "type": "object",
  "required": ["task_id", "score"],
  "properties": {
    "task_id": {"type": "string"},
    "step_id": {"type": "string"},
    "criteria": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "name": {"type": "string"},
          "score": {"type": "number"},
          "comment": {"type": "string"}
        }
      }
    },
    "score": {"type": "number"},
    "status": {"enum": ["ok", "needs_fix"]},
    "created_at": {"type": "string", "format": "date-time"}
  }
}
```

Contoh payload evaluator:

```json
{
  "task_id": "task-123",
  "criteria": [
    {"name": "coherence", "score": 0.8, "comment": "Logical but some gaps"},
    {"name": "factuality", "score": 0.7, "comment": "Missed one detail"}
  ],
  "score": 0.75,
  "status": "needs_fix"
}
```

---

## 33) RAG Dataset DDL (Draft)

```sql
CREATE TABLE rag_datasets (
  id UUID PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE rag_documents (
  id UUID PRIMARY KEY,
  dataset_id UUID REFERENCES rag_datasets(id),
  source TEXT,
  content TEXT,
  metadata JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE rag_chunks (
  id UUID PRIMARY KEY,
  doc_id UUID REFERENCES rag_documents(id),
  content TEXT,
  embedding VECTOR(1536), -- example dimension
  metadata JSONB
);
```

---

## 34) Deployment Topology Diagram

```mermaid
graph TD
  subgraph LocalDev[Local Dev]
    API[FastAPI API] --- DB[(Postgres)]
    API --- Redis[(Redis Streams)]
    API --- Vec[Qdrant/PGVector]
    Desktop[Desktop Router]
    Desktop --- API
  end

  subgraph Prod[Kubernetes]
    APICluster[API Pods]
    Orchestrator[Orchestrator Worker]
    Adapters[Agent Adapters]
    CapDaemons[Capability Workers]
    RAG[RAG Workers]
    Eval[Evaluator Workers]

    APICluster --- Bus[(NATS/Redis)]
    Orchestrator --- Bus
    Adapters --- Bus
    CapDaemons --- Bus
    RAG --- Bus
    Eval --- Bus

    APICluster --- DBProd[(Postgres HA)]
    APICluster --- VecProd[VectorDB]
    APICluster --- Store[MinIO/S3]
  end

  User[Web Admin] --- APICluster
  DesktopProd[Desktop Router] --- APICluster
```

---

## 35) Next Iterasi

* [ ] Definisikan **SDK JS** (untuk Web Admin & browser agent).
* [ ] Sketsa **Evaluator plugin API** (biar multi-metode scoring).
* [ ] Tambah **Sandboxing approach** (Docker/Firecracker) untuk capability berisiko.
* [ ] Draft **Audit event schema** (immutable logging).
