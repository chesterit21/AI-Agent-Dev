# src/platform/backend/resource_monitor.py
import asyncio
import psutil
import sqlite3
from datetime import datetime
import json

# --- GPU Fallback Handling ---
try:
    import GPUtil
    USE_GPUTIL = True
except ImportError:
    try:
        import pynvml
        pynvml.nvmlInit()
        USE_GPUTIL = False
    except ImportError:
        pynvml = None
        USE_GPUTIL = None

# --- Threshold Config ---
THRESHOLDS = {
    "cpu": 80.0,    # percent
    "ram": 85.0,    # percent
    "gpu": 90.0,    # percent
}

# --- SQLite Setup ---
DB_PATH = "resource_metrics.db"
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        cpu_percent REAL,
        ram_used_mb INTEGER,
        ram_total_mb INTEGER,
        ram_percent REAL,
        disk_read_mb INTEGER,
        disk_write_mb INTEGER,
        gpu_name TEXT,
        gpu_memory_total INTEGER,
        gpu_memory_used INTEGER,
        gpu_utilization REAL,
        event_type TEXT
    )
    """)
    conn.commit()
    conn.close()

def insert_metric(m):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    for gpu in m["payload"]["gpu"]:
        cur.execute("""
        INSERT INTO metrics (
            timestamp, cpu_percent,
            ram_used_mb, ram_total_mb, ram_percent,
            disk_read_mb, disk_write_mb,
            gpu_name, gpu_memory_total, gpu_memory_used, gpu_utilization,
            event_type
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            m["timestamp"], m["payload"]["cpu_percent"],
            m["payload"]["ram"]["used_mb"], m["payload"]["ram"]["total_mb"], m["payload"]["ram"]["percent"],
            m["payload"]["disk_io"]["read_mb"], m["payload"]["disk_io"]["write_mb"],
            gpu["name"], gpu["memory_total"], gpu["memory_used"], gpu["utilization"],
            m.get("event_type", "normal")
        ))
    conn.commit()
    conn.close()

# --- GPU Stats ---
def get_gpu_stats():
    gpus = []
    if USE_GPUTIL:
        for gpu in GPUtil.getGPUs():
            gpus.append({
                "name": gpu.name,
                "memory_total": gpu.memoryTotal * 1024 * 1024,
                "memory_used": gpu.memoryUsed * 1024 * 1024,
                "utilization": gpu.load * 100,
            })
    elif pynvml:
        count = pynvml.nvmlDeviceGetCount()
        for i in range(count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpus.append({
                "name": pynvml.nvmlDeviceGetName(handle),
                "memory_total": mem.total,
                "memory_used": mem.used,
                "utilization": util.gpu,
            })
    else:
        gpus.append({
            "name": "No GPU",
            "memory_total": 0,
            "memory_used": 0,
            "utilization": 0,
        })
    return gpus

# --- Metrics Collector ---
def collect_metrics():
    cpu_percent = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    disk = psutil.disk_io_counters()
    gpus = get_gpu_stats()

    return {
        "type": "resource_metrics",
        "timestamp": datetime.utcnow().isoformat(),
        "payload": {
            "cpu_percent": cpu_percent,
            "ram": {
                "used_mb": int(mem.used / (1024 * 1024)),
                "total_mb": int(mem.total / (1024 * 1024)),
                "percent": mem.percent,
            },
            "disk_io": {
                "read_mb": int(disk.read_bytes / (1024 * 1024)),
                "write_mb": int(disk.write_bytes / (1024 * 1024)),
            },
            "gpu": gpus,
        }
    }

# --- Event Hub Simulation ---
event_hub = asyncio.Queue()

async def publish_event(event):
    await event_hub.put(event)

async def consume_events():
    while True:
        event = await event_hub.get()
        print("[EVENT HUB] Broadcast:", json.dumps(event, indent=2))
        insert_metric(event)  # persist ke SQLite

# --- Threshold Policy ---
def check_thresholds(m):
    event_type = "normal"
    cpu = m["payload"]["cpu_percent"]
    ram = m["payload"]["ram"]["percent"]
    for gpu in m["payload"]["gpu"]:
        if cpu > THRESHOLDS["cpu"] or ram > THRESHOLDS["ram"] or gpu["utilization"] > THRESHOLDS["gpu"]:
            event_type = "warning"
        if cpu > THRESHOLDS["cpu"] + 10 or ram > THRESHOLDS["ram"] + 5 or gpu["utilization"] > THRESHOLDS["gpu"] + 5:
            event_type = "critical"
    m["event_type"] = event_type
    return m

# --- Main Loop ---
async def monitor(interval=3):
    while True:
        m = collect_metrics()
        m = check_thresholds(m)
        await publish_event(m)
        await asyncio.sleep(interval)

async def main():
    init_db()
    consumers = asyncio.create_task(consume_events())
    producers = asyncio.create_task(monitor())
    await asyncio.gather(consumers, producers)

if __name__ == "__main__":
    asyncio.run(main())
