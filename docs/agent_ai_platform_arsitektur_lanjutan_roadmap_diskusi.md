# Agent AI Platform — Arsitektur Lanjutan & Roadmap Diskusi

> Dokumen ini melanjutkan blueprint yang sudah ada: memperdalam desain arsitektur, alur data, komponen teknis, pertimbangan performa/keamanan, dan roadmap implementasi. Ditujukan agar kamu bisa langsung pakai sebagai referensi perancangan, diskusi, dan pengembangan iteratif.

---

## 1. Ringkasan Tujuan

- Platform modular untuk menjalankan *agents* AI lokal di laptop konsumer (target: GPU RTX 4060 8GB, RAM 64GB, CPU 24-core).
- Arsitektur terdistribusi ringan: **router agent** selalu hidup (low footprint), **worker agents** berat (1.3B/3B) on-demand.
- Fitur penting: sandboxed execution, RAG (Retriever + Vector DB), automated verification, logging auditable, permission & RBAC, integrasi VS Code & Desktop GUI.
- Fokus: modularitas, keamanan, observability, dan pengalaman developer (DX).

---

## 2. Gambaran Arsitektur Tingkat Tinggi

Komponen utama:

1. **Edge Router (Lightweight agent)** — menerima request pengguna, autentikasi, routing ke worker, caching, policy enforcement.
2. **Agent Registry / Manager** — katalog agents terdaftar, metadata (capabilities, resource profile, permissions), lifecycle (spawn/stop).
3. **Worker Agents (Model Runtimes)** — containerized/model-process per agent; dapat berupa 1.3B/3B quantized LLama/LLM lokal; lifecycle on-demand.
4. **Sandbox Executor** — menjalankan code/IO/OS-level tasks dari agents dengan pembatasan (filesystem, network, process limits).
5. **RAG / Retriever Layer** — embedding service, vector DB (disk-backed lokal, e.g., Milvus / Weaviate lokal / FAISS), document ingestion pipeline.
6. **Verifier / Validator** — rule-based + model-based verification; kontrak hasil (typesafe), policy checks.
7. **Logging & Telemetry** — structured logs, audit trail, traces, metrics; local storage + optional remote exports.
8. **Auth & RBAC** — token-based auth, agent-level permissions, role definitions, capability tokens.
9. **Desktop GUI & VSCode Integration** — CLI, GUI tray app, VSCode extension for dev/debug.
10. **IPC / API Gateway** — lokal API (gRPC + HTTP REST), socket/Unix-domain IPC for low-latency on same host.

---

## 3. Alur Data (High-level)

1. Pengguna meminta via GUI/CLI/VSCode -> Router.
2. Router memeriksa policy/auth, map ke Agent Capability.
3. Jika worker tersedia -> forward; jika tidak -> Agent Manager spin up worker (cold-start) sesuai profil resource.
4. Worker memanggil RAG (jika perlu) untuk contextual retrieval.
5. Worker mengeksekusi task; jika perlu akses eksternal -> delegate ke Sandbox Executor.
6. Hasil melewati Verifier -> Logging -> dikembalikan ke Router -> UI.

---

## 4. Detail Komponen & Interface

### 4.1 Edge Router
- Minimal memory footprint, single binary/service.
- Tanggung jawab: auth, rate-limit, routing, caching, health-check, policy enforcement.
- Interface: gRPC public + admin REST (loopback only).
- Health: liveness/readiness, metrics export via Prometheus endpoint.

### 4.2 Agent Registry / Manager
- Metadata: id, version, model-size, required-gpu-memory, max-concurrency, trust-level.
- Policies: which agents boleh akses network, file, usb, etc.
- Scale: maintains worker pool (warm pool for frequently-used agents).
- API: internal gRPC + admin REST.

### 4.3 Worker Agents (Model Runtimes)
- Isolasi proses: run per-container/process; prefer container runtime (podman/docker) or process+Namespacing.
- Runtime stack: quantized model loader (GGML / GGUF / GGML-like), inference server wrapper (HTTP/gRPC) -> adapter layer.
- Resource profile: worker advertises VRAM, CPU, threads.
- Lifecycle: cold-start <-> warm pool <-> graceful shutdown.

### 4.4 Sandbox Executor
- Must support syscall filtering (seccomp), chroot-like FS isolation, network sandboxing (deny by default), timeouts.
- Provide safe wrappers for IO (file read/write to allowed directories), subprocess spawning limited.
- Execution mode: dry-run (static analysis), constrained run, ephemeral container.

### 4.5 RAG & Vector DB
- Ingest pipelines: pdf/docx/markdown -> text cleaning -> chunking -> embedding.
- Embedding service: local model (tiny embedder) running as separate process for memory isolation.
- Vector DB options: FAISS (disk-backed + mmap), Milvus local, Weaviate, or SQLite+HNSW.
- Strategy: hybrid retrieval (bm25 + vector) for precision.

### 4.6 Verifier
- Two layers: rule-based (schemas/types, regexes, allowlists/denylists) + model-based verification (lightweight classifier).
- Use transactional checks: before returning result, record 'verifier verdict' into audit log.

### 4.7 Logging & Observability
- Structured logs (JSON), unique request ID, trace IDs.
- Telemetry: Prometheus metrics, local Loki/Log files, optional remote push.
- UI: traces, execution timeline per request, resource usage graphs.

### 4.8 Auth & RBAC
- Local accounts + external OAuth optional.
- RBAC model: roles -> capabilities -> agent access.
- Short-lived capability tokens for workers to access vector DB or filesystem mount points.

---

## 5. Integrasi Dev & UX

- **VSCode extension**: show agents, run/stop, log viewer, inspector for agent conversations, step-through debugger (simulate inputs), generate task scaffolding.
- **Desktop app (tray)**: quick query, start/stop router, monitor resource, notifications for cold-start delays.

---

## 6. Deployment & Resource Strategies (Target: RTX 4060 8GB)

- Model selection: 1.3B for common tasks; 3B for heavier tasks when GPU memory available.
- Quantization: use 4-bit / 8-bit quant options to fit into 8GB VRAM.
- CPU fallback: run smaller models on CPU; use mmap to stream model weights.
- Worker concurrency: limit parallel inferences to fit VRAM; e.g., 3B -> single concurrent; 1.3B -> 2-3 depending on memory.
- Disk caching: store tokenized model chunks and embeddings on fast NVMe when possible.

---

## 7. Security & Privacy Considerations

- Default-deny network for workers; explicit allowlist for connectors (calendar, files, internet).
- Secrets handling: use ephemeral mounts and short-lived tokens; never allow worker to read host ~/.ssh unless explicitly allowed.
- Auditable trails: every worker action that touches IO/external resources logged with signed record.
- Sandboxing + resource caps to avoid local DoS.

---

## 8. Testing & Verification Strategy

- Unit tests for each component interface.
- System tests: simulated user flows (cold start, RAG retrieval, sandboxed code exec).
- Fuzz tests: input fuzz to verifiers and sandbox.
- Benchmarks: latency cold vs warm, throughput, memory usage per model.

---

## 9. Roadmap Implementasi (fase)

**MVP (fase 0-1, 6-8 minggu)**
- Edge Router (simple), Agent Registry, simple 1.3B worker (CPU/GPU), local REST/gRPC.
- Basic RAG using FAISS or SQLite+HNSW, embedding via small local embedder.
- Simple Sandbox (process-level chroot-like), logging basic.
- VSCode extension: minimal (list agents, run query, view logs).

**v1 (fase 2, 8-12 minggu)**
- Warm pool management, RBAC, verifier basic rules, metrics & traces, improved sandbox seccomp.
- Desktop GUI + better VSCode debugging.
- Support for quantized 3B models and memory-aware scheduling.

**v2 (fase 3, ongoing)**
- Advanced verification (ML-based), plugin system for connectors, multi-user support, encrypted backups of vector DB, optional remote telemetry export.

---

## 10. Ekstensi & Plugin Architecture

- Agents sebagai plugin: tiap agent implement interface (capabilities, init, health, run, stop).
- Connector plugin: provide capability declarations (e.g., `file:read`, `network:http`), system checks and allowed roles.
- Marketplace/local registry: signed manifests for third-party agents.

---

## 11. Checklist Teknis (untuk sprint pertama)

- [ ] Edge Router prototype (gRPC + REST loopback)
- [ ] Agent Manager minimal (spawn worker process)
- [ ] Worker runtime wrapper (1.3B model load/run)
- [ ] Local vector DB with ingest pipeline
- [ ] Basic sandbox (chroot/process-limit)
- [ ] Logging + request ID propagation
- [ ] VSCode extension scaffolding

---

## 12. ASCII Diagram (quick)

```
+---------+      +---------+      +-----------+
|  Client | <--> |  Router | <--> | AgentMgr  |
+---------+      +----+----+      +----+------+
                       |               |
                       |               v
                       |           +-------+
                       |           |Worker |
                       |           +---+---+
                       |               |
                       v               v
                 +-----------+     +--------+
                 | VectorDB  |     |Sandbox |
                 +-----------+     +--------+
```

---

## 13. PlantUML (untuk dijalankan nanti jika butuh)

```plantuml
@startuml
actor User
participant Router
participant AgentManager
participant Worker
participant VectorDB
participant Sandbox
User -> Router: request
Router -> AgentManager: find/alloc worker
AgentManager -> Worker: start/run
Worker -> VectorDB: retrieve(context)
Worker -> Sandbox: exec(code)
Worker -> Router: result
Router -> User: response
@enduml
```

---

## 14. Topik Diskusi Selanjutnya (Roadmap chat)

1. Pemilihan teknologi spesifik: opsi vector DB, embedder, model runtime.
2. Detil protokol internal: gRPC proto examples, schema request/response.
3. Desain sandbox: praktik terbaik (seccomp, namespaces, firejail vs containers).
4. Warm pool & scheduling heuristics (LRU, cost-based scheduler).
5. Verifier: rule DSL + model-based verifier architecture.
6. Dev DX: VSCode extension API, logging UX, debugging storyboards.

---

## 15. Catatan Akhir

Dokumen ini didesain sebagai living blueprint — bisa di-expand per topik. Pilih topik dari bagian *Topik Diskusi Selanjutnya* dan saya akan *langsung* memperdalam (diagram, proto, checklist, atau code scaffold) di chat berikutnya.

---

*Created for: roadmap diskusi lanjutan. Jika mau, saya bisa pecah menjadi beberapa halaman (mis. 1: komponen, 2: infra & sandbox, 3: RAG & vector DB, 4: verifier & security).*

# Bagian 1: Komponen Tambahan

+----------------------+
|  Tray / Desktop UI   |
+----------+-----------+
           ↑ WS Events
+----------+-----------+
|   Router / EventHub  |
| (FastAPI + EventBus) |
+----------+-----------+
           ↑
           | Metrics Stream (CPU, RAM, GPU)
           |
+----------+-----------+
| Resource Monitor     |
| (psutil/nvidia-smi)  |
+----------+-----------+
           ↓
    Actions / Alerts
