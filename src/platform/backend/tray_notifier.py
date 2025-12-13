# src/platform/backend/try_notifier.py
import asyncio
from loguru import logger
from plyer import notification

from src.platform.backend.event_hub import EventHub


class TrayNotifier:
    def __init__(self, hub: EventHub):
        self.hub = hub
        self.hub.subscribe("resource_alert", self.handle_alert)

    async def handle_alert(self, message: dict):
        alerts = message.get("alerts", [])
        if not alerts:
            return

        title = "⚠️ Resource Alert"
        body = "\n".join(alerts)

        # Tampilkan popup notif di tray
        notification.notify(
            title=title,
            message=body,
            app_name="AgentAI Monitor",
            timeout=5  # detik
        )

        logger.warning(f"TrayNotifier → {body}")


async def main():
    hub = EventHub()
    TrayNotifier(hub)

    logger.info("TrayNotifier aktif. Menunggu resource_alert...")
    while True:
        await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())
