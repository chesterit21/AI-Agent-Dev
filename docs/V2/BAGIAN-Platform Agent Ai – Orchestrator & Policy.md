# Platform Agent AI — Orchestrator & Policy

## Orchestrator State Machine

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

### Notes

* Semua transisi emit event `task.updated`.
* Step granular: tiap tool_call juga punya lifecycle `PENDING → RUNNING → DONE/FAILED`.

---

## Orchestrator Responsibilities

* **Planner**: breakdown goal menjadi steps.
* **Scheduler**: assign step → agent/adapter/tool.
* **Executor**: jalankan step dengan monitoring & retries.
* **State Manager**: track status task & step.
* **Event Emitter**: publish ke bus (`task.created`, `task.updated`, dll.).
* **Session Manager**: koordinasi multi-agent collaboration.

---

## Policy Engine

### Tri-state Decision

* **ALLOW**: eksekusi langsung.
* **DENY**: blokir.
* **NEED_APPROVAL**: minta user approval via Desktop Router.

### Example Rules (oso)

```python
allow(user, "exec", capability) if
  capability.name = "file.write" and
  capability.args.path.starts_with("/workspace").

require_approval(user, "exec", capability) if
  capability.name = "shell.exec" and
  contains(capability.args.command, "curl").

deny(user, "exec", capability) if
  capability.name = "shell.exec" and
  contains(capability.args.command, "rm -rf").
```

### Example Rules (OPA Rego)

```rego
package policy

allow {
  input.capability.name == "file.write"
  startswith(input.capability.args.path, "/workspace")
}

need_approval {
  input.capability.name == "shell.exec"
  contains(input.capability.args.command, "curl")
}

deny {
  input.capability.name == "shell.exec"
  contains(input.capability.args.command, "rm -rf")
}
```

---

## Policy Decision Schema

```json
{
  "decision": "NEED_APPROVAL",
  "reason": "shell.exec contains curl",
  "approval_token": "appr_01H...",
  "expires_at": "2025-09-30T04:20:00Z"
}
```

---

## Integration Flow (Approval)

1. Orchestrator → Policy Engine: evaluate(capability).
2. Policy Engine → Orchestrator: `NEED_APPROVAL`.
3. Orchestrator emit event `task.updated (NEED_APPROVAL)`.
4. API push ke Desktop Router (via WS/SSE).
5. User approve/deny.
6. Desktop Router → API: `/policy/confirm`.
7. Orchestrator lanjut eksekusi atau fail.

---

## Message Bus Topics (Policy/Orchestration)

* `task.created`
* `task.updated`
* `task.step.started`
* `task.step.completed`
* `policy.decision`
* `cap.exec`
* `cap.result`

Format:

```json
{ "type": "task.updated", "timestamp": "...", "payload": { "id": "task-1", "status": "NEED_APPROVAL" } }
```

---

## Next Steps

* [ ] Definisikan **Planner API** (input: goal, output: plan JSON).
* [ ] Tambah **Retry Policy** (per step & capability).
* [ ] Integrasi Policy Engine (oso/OPA) dengan runtime config.
* [ ] Implementasi **Approval Modal** di Desktop Router.
* [ ] Audit trail: semua decision (ALLOW/DENY/NEED_APPROVAL) dicatat immutable.
