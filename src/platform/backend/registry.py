# src/platform/core/registry.py

from typing import List, Dict

# sementara statis, nanti bisa load dari file/DB
REGISTERED_AGENTS: List[Dict] = [
    {"id": "agent-1", "name": "Local-LLM-1.3B", "status": "ready"},
    {"id": "agent-2", "name": "Local-LLM-3B", "status": "offline"},
]

def get_agent_list() -> List[Dict]:
    return REGISTERED_AGENTS
