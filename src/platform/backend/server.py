# src/platform/backend/server.py
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import os
import time
from pathlib import Path
from typing import Dict
from fastapi import FastAPI
from . import event_hub

app = FastAPI()
app.include_router(event_hub.router)


# serve static assets (place index.html, js, css under desktop/static)
static_dir = Path(__file__).parent / "static"
if not static_dir.exists():
    static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/desktop/static", StaticFiles(directory=str(static_dir)), name="static")

# desktop UI route
@app.get("/desktop", response_class=HTMLResponse)
async def desktop_ui():
    index_path = static_dir / "index.html"
    if not index_path.exists():
        return HTMLResponse("<h2>Desktop UI not found. Masukkan file desktop/static/index.html</h2>")
    return HTMLResponse(index_path.read_text(encoding="utf-8"))

# reuse existing /api/agents route OR provide a simple list here for demo
@app.get("/api/agents")
async def api_agents():
    # dummy same as registry
    agents = [
        {"id": "agent-1", "name": "Local-LLM-1.3B", "status": "ready"},
        {"id": "agent-2", "name": "Local-LLM-3B", "status": "offline"},
    ]
    return {"available_agents": agents}

# exec-request: frontend initiates action; backend replies that permission is required
@app.post("/api/exec-request")
async def api_exec_request(payload: Dict):
    # payload example: {"action":"create_file","path":"./tmp/test.txt","content":"hello"}
    # For demo: respond that permission is required (desktop should show toast)
    action = payload.get("action", "unknown")
    return JSONResponse({"need_permission": True, "permission_prompt": f"Allow platform to run: {action}?"})

# exec-confirm: frontend confirms permission; backend performs action (dummy safe ops)
@app.post("/api/exec-confirm")
async def api_exec_confirm(payload: Dict):
    action = payload.get("action")
    # Simple safe demo actions only:
    if action == "create_file":
        path = payload.get("path", "./tmp/demo_out.txt")
        content = payload.get("content", "demo")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return {"status": "ok", "detail": f"file created: {path}"}
    elif action == "echo":
        msg = payload.get("message", "")
        # pretend execution latency
        time.sleep(0.6)
        return {"status": "ok", "detail": f"echo: {msg}"}
    else:
        return JSONResponse({"status": "error", "detail": "unknown action"}, status_code=400)
