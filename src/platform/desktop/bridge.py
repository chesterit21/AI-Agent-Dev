"""
bridge.py
Jembatan komunikasi UI <-> Backend FastAPI
"""

import httpx

API_URL = "http://127.0.0.1:8001"


class AgentBridge:
    def __init__(self, api_url: str = API_URL, token: str = "dev-token"):
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def get_agents(self) -> list[dict]:
        """Ambil daftar agents dari API"""
        try:
            resp = httpx.get(f"{self.api_url}/api/agents", headers=self.headers, timeout=5)
            resp.raise_for_status()
            return resp.json().get("available_agents", [])
        except Exception as e:
            print(f"[bridge] Error get_agents: {e}")
            return []

    def ping(self) -> dict:
        """Test koneksi API"""
        try:
            resp = httpx.get(f"{self.api_url}/ping", timeout=3)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def exec_request(self, agent_id: str, command: str) -> dict:
        """Kirim perintah eksekusi ke agent"""
        try:
            resp = httpx.post(
                f"{self.api_url}/api/exec-request",
                headers=self.headers,
                json={"agent_id": agent_id, "command": command},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def exec_confirm(self, task_id: str, allow: bool) -> dict:
        """Konfirmasi eksekusi perintah (Yes/No)"""
        try:
            resp = httpx.post(
                f"{self.api_url}/api/exec-confirm",
                headers=self.headers,
                json={"task_id": task_id, "allow": allow},
                timeout=5,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"status": "error", "message": str(e)}
