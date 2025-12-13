# <b>Versi 1 : <b/>
# Tray Notification — Draft Final & Implementation


Dokumen ini berisi: draft final Event Schema v1, desain arsitektur ringkas, dan implementasi contoh minimal (router event hub, worker sample, tray client). Kode contoh ditulis untuk mudah dipakai sebagai starting point.

> **Catatan**: kode contoh bersifat minimal dan pedagogis — perlu penguatan (auth, TLS, rate limit, reconnection backoff, error handling lebih lengkap) untuk produksi.

---

## 1. Pilihan arsitektur

* **Event-driven**: Router sebagai Event Hub (publish/subscribe).
* Transport: **WebSocket lokal (ws://127.0.0.1:PORT)** untuk kemudahan cross-platform.
* Semua event dikirim sebagai JSON ter-typed.
* Subscriber: Tray, Dashboard, VSCode plugin — semua subscribe ke Router.

---

## 2. Event Schema v1 (final draft)

Tiap event adalah JSON dengan minimal field `{ "type": "<type>", "timestamp": "ISO8601", "payload": {...} }`.

### Daftar tipe event (ringkas)

1. `status` — update state komponen
2. `task_result` — hasil task
3. `permission_request` — worker minta konfirmasi user
4. `permission_response` — jawaban user
5. `log` — pesan log berlevel
6. `health` — heartbeat / health metrics
7. `worker_lifecycle` — spin-up / spin-down / crash
8. `alert` — critical alert (fatal error / OOM)

### Contoh payload lengkap

* **status**

```json
{
  "type": "status",
  "timestamp": "2025-09-29T22:00:00+07:00",
  "payload": {
    "component": "worker-2",
    "state": "running",
    "cpu": 12.4,
    "gpu": 35.7,
    "tags": ["llm-1.3b"]
  }
}
```

* **task_result**

```json
{
  "type": "task_result",
  "timestamp": "...",
  "payload": {
    "task_id": "abc123",
    "worker": "worker-1",
    "status": "success",
    "summary": "done",
    "artifact": "/path/to/out.txt"
  }
}
```

* **permission_request**

```json
{
  "type": "permission_request",
  "timestamp": "...",
  "payload": {
    "request_id": "perm_456",
    "worker": "worker-3",
    "action": "file_access",
    "path": "/home/user/data.csv",
    "reason": "needs dataset to run eval"
  }
}
```

* **permission_response** (reply from Tray/User)

```json
{
  "type": "permission_response",
  "timestamp": "...",
  "payload": {
    "request_id": "perm_456",
    "decision": "allow",
    "user": "cecep"
  }
}
```

---

## 3. Implementasi contoh (file-file)

Isi contoh ini ada 3 file utama:

* `router.py` — minimal WebSocket server + event bus
* `worker_sample.py` — contoh worker yang connect dan kirim event
* `tray_client.py` — contoh tray app yang subscribe (pystray + plyer)
* `requirements.txt`

> Jalankan semua pada `127.0.0.1`, port 8765 (default). Server harus dijalankan dulu.

---

### requirements.txt

```
websockets==11.0.3
asyncio
pystray
Pillow
plyer
```

> `pystray` membutuhkan `Pillow` untuk icon handling. Pada Linux, pastikan dependency GUI tersedia.

---

### router.py (minimal event hub)

```python
# router.py
import asyncio
import json
import logging
import websockets
from datetime import datetime

logging.basicConfig(level=logging.INFO)
PORT = 8765

clients = set()

async def register(ws):
    clients.add(ws)
    logging.info(f"Client connected: {ws.remote_address}")

async def unregister(ws):
    clients.discard(ws)
    logging.info(f"Client disconnected: {ws.remote_address}")

async def broadcast(message):
    if not clients:
        return
    data = json.dumps(message)
    await asyncio.gather(*[c.send(data) for c in clients], return_exceptions=True)

async def handler(ws, path):
    await register(ws)
    try:
        async for msg in ws:
            # Accept commands from subscribers (e.g., permission_response)
            try:
                obj = json.loads(msg)
            except Exception:
                logging.exception("Invalid JSON from client")
                continue
            logging.info(f"Received message from client: {obj}")
            # If message is a permission_response, forward to interested parties
            # In this minimal router we simply broadcast it so workers/listeners can handle
            if obj.get('type') == 'permission_response':
                await broadcast(obj)
    finally:
        await unregister(ws)

async def health_heartbeat():
    while True:
        h = {
            'type': 'health',
            'timestamp': datetime.now().isoformat(),
            'payload': {'router': 'alive'}
        }
        await broadcast(h)
        await asyncio.sleep(10)

async def main():
    logging.info(f"Starting router on ws://127.0.0.1:{PORT}")
    server = await websockets.serve(handler, '127.0.0.1', PORT)
    asyncio.create_task(health_heartbeat())
    await server.wait_closed()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Router stopped")
```

---

### worker_sample.py (kirim status, task_result, permission_request)

```python
# worker_sample.py
import asyncio
import websockets
import json
from datetime import datetime

URI = 'ws://127.0.0.1:8765'

async def run_worker():
    async with websockets.connect(URI) as ws:
        # kirim status
        status = {
            'type': 'status',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'component': 'worker-1',
                'state': 'running',
                'cpu': 5.2
            }
        }
        await ws.send(json.dumps(status))

        # simulasi task done
        await asyncio.sleep(2)
        task = {
            'type': 'task_result',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'task_id': 'task-001',
                'worker': 'worker-1',
                'status': 'success',
                'artifact': '/tmp/out.txt'
            }
        }
        await ws.send(json.dumps(task))

        # simulasi permission request
        await asyncio.sleep(1)
        perm = {
            'type': 'permission_request',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'request_id': 'perm-001',
                'worker': 'worker-1',
                'action': 'file_access',
                'path': '/home/user/data.csv',
                'reason': 'need dataset'
            }
        }
        await ws.send(json.dumps(perm))

        # listen for responses (permission_response broadcast by router)
        async for msg in ws:
            obj = json.loads(msg)
            if obj.get('type') == 'permission_response':
                if obj['payload'].get('request_id') == 'perm-001':
                    print('Permission decision received:', obj['payload'])
                    break

if __name__ == '__main__':
    asyncio.run(run_worker())
```

---

### tray_client.py (pystray + websocket client)

```python
# tray_client.py
import asyncio
import threading
import json
from datetime import datetime
import websockets
import sys

# UI libs
from PIL import Image, ImageDraw
import pystray
from plyer import notification

URI = 'ws://127.0.0.1:8765'

# helpers: create a simple icon
def create_image(color1=(0,255,0)):
    # create a 64x64 icon
    image = Image.new('RGB', (64, 64), color1)
    d = ImageDraw.Draw(image)
    d.rectangle([16,16,48,48], fill=(255,255,255))
    return image

async def ws_listen(on_event):
    async for ws in websockets.connect(URI):
        try:
            async for msg in ws:
                try:
                    evt = json.loads(msg)
                except Exception:
                    continue
                on_event(evt, ws)
        except Exception:
            await asyncio.sleep(1)
            continue

def handle_event(evt, ws):
    t = evt.get('type')
    if t == 'status':
        payload = evt.get('payload', {})
        # update tooltip or icon state logic here (simplified)
        notification.notify(title='Status', message=f"{payload.get('component')} -> {payload.get('state')}")
    elif t == 'task_result':
        p = evt.get('payload', {})
        notification.notify(title='Task', message=f"{p.get('worker')} {p.get('task_id')} {p.get('status')}")
    elif t == 'permission_request':
        p = evt.get('payload', {})
        # show notification with instruction to open UI (simple approach)
        notification.notify(title='Permission Request', message=f"{p.get('worker')} requests {p.get('action')} {p.get('path')}")

# run pystray in thread
def run_tray():
    icon = pystray.Icon('agent_tray')
    icon.icon = create_image()
    icon.title = 'Agent Router Tray'

    def on_clicked(icon, item):
        # placeholder for menu action
        pass

    icon.menu = pystray.Menu(pystray.MenuItem('Quit', lambda: icon.stop()))

    # start websocket listener in background asyncio loop
    loop = asyncio.new_event_loop()
    threading.Thread(target=lambda: loop.run_until_complete(ws_listen(handle_event)), daemon=True).start()

    icon.run()

if __name__ == '__main__':
    run_tray()
```

---

## 4. Deployment & Run (local testing)

1. `pip install -r requirements.txt`
2. `python router.py`  (jalankan dulu)
3. `python tray_client.py` (tray akan muncul — pada headless server warning)
4. `python worker_sample.py`

Catatan: pada Linux headless, plyer/OS notification mungkin butuh `libnotify`/dbus.

---

## 5. Production hardening (next steps)

* Gunakan **authentication** (mutual TLS atau token) pada WebSocket.
* Tambahkan **reconnect/backoff** dan **heartbeat** per-subscriber.
* Rate-limit dan batching untuk broadcast besar.
* Event persistence (opsional): simpan events penting ke DB untuk audit/log replay.
* Per-route permissions & signing untuk permission_response.
* Enforce size limits & schema validation (jsonschema) pada Router.

---

## 6. Security & Privacy

* Jangan kirim konten sensitif (file contents) melalui event bus; gunakan references/artifact pointers.
* Permission requests must include minimum info and reason; logs should redact PII.

---

## 7. Next steps (opsional)

* Implementasi retry/backoff di `tray_client.py`
* Add menu actions: open Dashboard, quick worker controls
* Add icon state change (change color) based on aggregated health metrics
* Integrasi ke systemd / service manager untuk tray & router autostart

---

Jika mau, saya bisa:

* 1. Modifikasi contoh agar menggunakan TLS + token auth.
* 2. Tambah JSON Schema + validation di `router.py`.
* 3. Buat versi yang menggunakan ZeroMQ atau Unix Domain Socket untuk perf.

Pilih salah satu atau sebutkan kebutuhan lain dan saya lanjutkan.

Sipp — draft final + implementasi sudah saya buat di canvas berjudul **"Tray Notification — Draft Final & Implementation"**.
Buka dokumen itu untuk melihat schema, diagrams, dan kode contoh (`router.py`, `worker_sample.py`, `tray_client.py`, `requirements.txt`) lengkap.

Mau saya lanjutkan dengan salah satu dari ini:

1. Tambah **JSON Schema validation** di `router.py`.
2. Tambah **auth (token/TLS)** untuk WebSocket.
3. Buatkan **versi IPC (Unix Domain Socket / Named Pipe)** untuk lebih aman & cepat di local.

============================================================================================

# <b>Versi 2 : <b/>

# Tray Notification — Final Refactor (Project Structure)

Refactor kode tray notification & event hub sesuai struktur proyek `AI-Agent-Dev/`.

---

## 📂 Struktur Final

```
AI-Agent-Dev/
│
├── src/
│   ├── platform/
│   │   ├── backend/              
│   │   │   ├── __init__.py
│   │   │   ├── server.py
│   │   │   ├── registry.py
│   │   │   ├── router.py         # API endpoints FastAPI
│   │   │   ├── event_hub.py      # <─ Event Bus (WebSocket server)
│   │   │   ├── auth.py
│   │   │   ├── logging.py
│   │   │   └── ...
│   │   │
│   │   ├── desktop/
│   │   │   ├── __init__.py
│   │   │   ├── main_ui.py
│   │   │   ├── tray.py           # <─ Tray app & notif listener
│   │   │   ├── bridge.py
│   │   │   └── run_desktop.py
│   │   │
│   │   ├── agents/
│   │   │   ├── base_agent.py
│   │   │   ├── echo_agent.py
│   │   │   ├── worker_sample.py  # <─ Worker sample untuk test event bus
│   │   │   └── ...
│   │   │
│   │   └── core/
│   │       ├── events.py         # <─ Definisi schema & helper event
│   │       └── ...
│   │
│   └── ...
│
├── requirements.txt
└── README.md
```

---

## 1. `backend/event_hub.py`

```python
# src/platform/backend/event_hub.py
import asyncio
import json
import logging
import websockets
from datetime import datetime

logging.basicConfig(level=logging.INFO)
PORT = 8765
clients = set()

async def register(ws):
    clients.add(ws)
    logging.info(f"Client connected: {ws.remote_address}")

async def unregister(ws):
    clients.discard(ws)
    logging.info(f"Client disconnected: {ws.remote_address}")

async def broadcast(message):
    if not clients:
        return
    data = json.dumps(message)
    await asyncio.gather(*[c.send(data) for c in clients], return_exceptions=True)

async def handler(ws, path):
    await register(ws)
    try:
        async for msg in ws:
            try:
                obj = json.loads(msg)
            except Exception:
                logging.exception("Invalid JSON from client")
                continue
            logging.info(f"Received: {obj}")
            if obj.get('type') == 'permission_response':
                await broadcast(obj)
    finally:
        await unregister(ws)

async def health_heartbeat():
    while True:
        h = {
            'type': 'health',
            'timestamp': datetime.now().isoformat(),
            'payload': {'router': 'alive'}
        }
        await broadcast(h)
        await asyncio.sleep(10)

async def main():
    logging.info(f"EventHub running ws://127.0.0.1:{PORT}")
    server = await websockets.serve(handler, '127.0.0.1', PORT)
    asyncio.create_task(health_heartbeat())
    await server.wait_closed()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("EventHub stopped")
```

---

## 2. `desktop/tray.py`

```python
# src/platform/desktop/tray.py
import asyncio
import threading
import json
import websockets
from PIL import Image, ImageDraw
import pystray
from plyer import notification

URI = 'ws://127.0.0.1:8765'

# Simple green icon
def create_image(color=(0,255,0)):
    img = Image.new('RGB', (64, 64), color)
    d = ImageDraw.Draw(img)
    d.rectangle([16,16,48,48], fill=(255,255,255))
    return img

def handle_event(evt, ws):
    t = evt.get('type')
    if t == 'status':
        p = evt.get('payload', {})
        notification.notify(title='Status', message=f"{p.get('component')} {p.get('state')}")
    elif t == 'task_result':
        p = evt.get('payload', {})
        notification.notify(title='Task Done', message=f"{p.get('worker')} {p.get('task_id')} {p.get('status')}")
    elif t == 'permission_request':
        p = evt.get('payload', {})
        notification.notify(title='Permission Request', message=f"{p.get('worker')} wants {p.get('action')} {p.get('path')}")

async def ws_listen(on_event):
    async for ws in websockets.connect(URI):
        try:
            async for msg in ws:
                try:
                    evt = json.loads(msg)
                except Exception:
                    continue
                on_event(evt, ws)
        except Exception:
            await asyncio.sleep(1)
            continue

def run_tray():
    icon = pystray.Icon('agent_tray')
    icon.icon = create_image()
    icon.title = 'Agent Router Tray'
    icon.menu = pystray.Menu(pystray.MenuItem('Quit', lambda: icon.stop()))

    loop = asyncio.new_event_loop()
    threading.Thread(target=lambda: loop.run_until_complete(ws_listen(handle_event)), daemon=True).start()

    icon.run()

if __name__ == '__main__':
    run_tray()
```

---

## 3. `agents/worker_sample.py`

```python
# src/platform/agents/worker_sample.py
import asyncio
import websockets
import json
from datetime import datetime

URI = 'ws://127.0.0.1:8765'

async def run_worker():
    async with websockets.connect(URI) as ws:
        status = {
            'type': 'status',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'component': 'worker-1',
                'state': 'running',
                'cpu': 5.2
            }
        }
        await ws.send(json.dumps(status))

        await asyncio.sleep(2)
        task = {
            'type': 'task_result',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'task_id': 'task-001',
                'worker': 'worker-1',
                'status': 'success',
                'artifact': '/tmp/out.txt'
            }
        }
        await ws.send(json.dumps(task))

        await asyncio.sleep(1)
        perm = {
            'type': 'permission_request',
            'timestamp': datetime.now().isoformat(),
            'payload': {
                'request_id': 'perm-001',
                'worker': 'worker-1',
                'action': 'file_access',
                'path': '/home/user/data.csv',
                'reason': 'need dataset'
            }
        }
        await ws.send(json.dumps(perm))

        async for msg in ws:
            obj = json.loads(msg)
            if obj.get('type') == 'permission_response':
                if obj['payload'].get('request_id') == 'perm-001':
                    print('Permission decision received:', obj['payload'])
                    break

if __name__ == '__main__':
    asyncio.run(run_worker())
```

---

## 4. `core/events.py`

```python
# src/platform/core/events.py
from pydantic import BaseModel
from typing import Optional, Any, Dict
from datetime import datetime

class Event(BaseModel):
    type: str
    timestamp: str
    payload: Dict[str, Any]

    @staticmethod
    def new(event_type: str, payload: Dict[str, Any]):
        return Event(
            type=event_type,
            timestamp=datetime.now().isoformat(),
            payload=payload
        )
```

---

## Cara Jalankan (local test)

1. `python src/platform/backend/event_hub.py`
2. `python src/platform/desktop/tray.py`
3. `python src/platform/agents/worker_sample.py`

Tray akan muncul + notifikasi jalan ketika worker kirim event.

---

## Next Steps

* Integrasi `event_hub` dengan FastAPI (`server.py`) → unified backend.
* Gunakan `core/events.py` di semua komponen agar schema konsisten.
* Tambah menu action di `tray.py` untuk Start/Stop Worker, Open Dashboard, dll.
