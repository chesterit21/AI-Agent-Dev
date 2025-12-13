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