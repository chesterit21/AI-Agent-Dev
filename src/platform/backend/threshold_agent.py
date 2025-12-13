# src/platform/backend/threshold_agent.py
import asyncio
import json
import datetime
from loguru import logger

# Import EventHub lokal
from src.platform.backend.event_hub import EventHub
from src.platform.backend.db_helpers import insert_metric

# Konfigurasi Thresholds
THRESHOLDS = {
    "cpu": 80.0,    # percent
    "ram": 85.0,    # percent
    "gpu": 90.0,    # percent
}


class ThresholdAgent:
    def __init__(self, hub: EventHub):
        self.hub = hub
        self.hub.subscribe("resource_metrics", self.handle_metrics)

    async def handle_metrics(self, message: dict):
        """Cek metrics apakah melewati threshold"""
        try:
            payload = message.get("payload", {})
            alerts = []

            # CPU
            if payload.get("cpu_percent", 0) > THRESHOLDS["cpu"]:
                alerts.append(f"CPU {payload['cpu_percent']}% > {THRESHOLDS['cpu']}%")

            # RAM
            ram = payload.get("ram", {})
            if ram and ram.get("percent", 0) > THRESHOLDS["ram"]:
                alerts.append(f"RAM {ram['percent']}% > {THRESHOLDS['ram']}%")

            # GPU
            for gpu in payload.get("gpu", []):
                utilization = gpu.get("utilization", 0)
                if utilization > THRESHOLDS["gpu"]:
                    alerts.append(
                        f"GPU {gpu.get('name','Unknown')} {utilization}% > {THRESHOLDS['gpu']}%"
                    )

            # Simpan ke DB (historical)
            insert_metric(payload)

            # Jika ada alert, publish ke EventHub
            if alerts:
                alert_event = {
                    "type": "resource_alert",
                    "timestamp": datetime.datetime.utcnow().isoformat(),
                    "alerts": alerts,
                    "payload": payload
                }
                logger.warning(f"[ALERT] {alerts}")
                await self.hub.publish("resource_alert", alert_event)

        except Exception as e:
            logger.error(f"Error in ThresholdAgent: {e}")


async def main():
    hub = EventHub()
    agent = ThresholdAgent(hub)

    logger.info("ThresholdAgent started. Listening for metrics...")
    while True:
        await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())
