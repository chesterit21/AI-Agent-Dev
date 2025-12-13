# Platform Agent AI — Big Picture

## Visi

Membangun satu **Platform AI Agents** sebagai wadah semua agen, dengan:

* **Agent Router** (selalu hidup di Desktop)
* **Web Admin** (registrasi, monitoring, policy)
* **Extensible Framework** untuk integrasi AutoGen, LangChain, CrewAI, Agent-S, dsb.
* **Capabilities Layer** untuk akses OS & API eksternal dengan sandbox & approval
* **RAG + Evaluator** untuk knowledge & quality loop
* **Arsitektur modular**: monolith modular → siap dipecah microservices

## Pilar Utama

1. **Agent Registry & Router**

   * Semua agen AI terdaftar (role, adapter, model)
   * Agent Router selalu hidup, jadi hub komunikasi

2. **Task & Orchestration**

   * User submit task → orchestrator plan steps → pilih agent & tools
   * State machine dengan event-sourcing
   * Support multi-agent collaboration & debate

3. **Capabilities & Policy**

   * Fungsi OS & API (file, shell, email, db, msword, dll.)
   * Catalog dengan JSON Schema (tool-calling)
   * Policy engine (ALLOW/DENY/NEED_APPROVAL)
   * Sandbox untuk eksekusi berisiko

4. **RAG Layer**

   * Dataset management (ingest, index, query)
   * Vector DB + retriever hybrid
   * Jadi sumber konteks untuk agen

5. **Evaluator**

   * Skoring hasil agen (quality, safety, latency)
   * Feedback loop ke orchestrator
   * Plugin API untuk berbagai metode evaluasi

6. **UI/UX**

   * Desktop Router: always-on, human-in-the-loop
   * Web Admin: hanya bisa dibuka via Desktop OTT (gated)
   * Tray notifier: status & alert

7. **Infra & Deployment**

   * Monorepo modular
   * Local dev: Docker Compose (Postgres, Redis, VectorDB)
   * Prod: K8s dengan bus (Redis/NATS), HA DB, observability (OTEL, Prometheus, Loki)

## Roadmap Besar

* **Phase 1:** Core + Desktop UI + Agent Registry minimal + Policy approval
* **Phase 2:** RAG pipeline + Adapter pertama (LangChain/AutoGen)
* **Phase 3:** Multi-agent orchestration + Evaluator
* **Phase 4:** Sandbox, secrets, observability, scale-out microservices

## Prinsip Desain

* **Contract-first**: semua tool/capability pakai JSON Schema
* **Event-driven**: semua state transisi → event
* **Extensible**: tambah capability/adapter cukup plugin
* **Secure-by-default**: policy, audit, sandbox
* **Observability**: trace, log, metrics by default
