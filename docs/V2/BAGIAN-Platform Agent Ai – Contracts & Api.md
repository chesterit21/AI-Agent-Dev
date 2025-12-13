# Platform Agent AI — Contracts & API

## Core Contracts (JSON Schema v1)

### ModelProvider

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

### Agent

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

### Capability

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

### Task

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

### TaskStep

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

### PolicyDecision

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

## OpenAPI v1 – Sketch (YAML)

```yaml
openapi: 3.0.3
info:
  title: Agent Platform API
  version: 1.0.0
servers:
  - url: https://platform.local/api/v1
  - url: http://localhost:8001/api/v1

paths:
  /agents: { get: { summary: List agents }, post: { summary: Create agent } }
  /agents/{id}: { get: { summary: Get agent }, patch: { summary: Update agent } }
  /tasks: { get: { summary: List tasks }, post: { summary: Create task } }
  /tasks/{id}: { get: { summary: Get task status } }
  /tasks/{id}/steps: { get: { summary: Get task steps } }
  /policy/prepare: { post: { summary: Evaluate capability execution } }
  /policy/confirm: { post: { summary: Confirm approval decision } }
  /capabilities: { get: { summary: List capabilities }, post: { summary: Register capability } }
  /rag/datasets: { get: { summary: List datasets }, post: { summary: Create dataset } }
  /rag/ingest: { post: { summary: Ingest documents } }
  /rag/query: { post: { summary: Query with RAG } }
  /events/subscribe: { get: { summary: SSE for updates } }
  /ott: { post: { summary: Issue one-time token } }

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
```

---

## Contoh Payloads

**Create Task**

```json
{
  "goal": "Ringkas dokumen PRD jadi 8 poin",
  "agent_id": "agent-doc-summarizer",
  "inputs": { "doc_url": "s3://bucket/prd.md" }
}
```

**Policy Decision Response**

```json
{
  "decision": "NEED_APPROVAL",
  "reason": "shell.exec contains dangerous patterns",
  "approval_token": "appr_01H...",
  "expires_at": "2025-09-30T04:20:00Z"
}
```

---

## Event Topics (Message Bus)

* `agent.created`
* `task.created`
* `task.updated`
* `policy.decision`
* `cap.exec`
* `cap.result`
* `rag.ingest`
* `alert.resource`

Format standar:

```json
{ "type": "task.updated", "timestamp": "...", "payload": { ... } }
```
