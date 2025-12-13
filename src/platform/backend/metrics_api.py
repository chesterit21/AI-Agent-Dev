# src/platform/backend/metrics_api.py
from fastapi import FastAPI, Query, HTTPException
from typing import Optional
import uvicorn
import logging

from src.platform.backend.metrics_query import query_metrics

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Resource Metrics API")

@app.get("/metrics")
def get_metrics(
    event_type: Optional[str] = Query(None, description="Filter by event_type: normal/warning/critical"),
    start_time: Optional[str] = Query(None, description="Start timestamp (ISO 8601)"),
    end_time: Optional[str] = Query(None, description="End timestamp (ISO 8601)"),
    limit: int = Query(100, description="Max number of records")
):
    try:
        metrics = query_metrics(
            event_type=event_type,
            start_time=start_time,
            end_time=end_time,
            limit=limit
        )
        return {"count": len(metrics), "results": metrics}
    except Exception as e:
        logger.error(f"Error fetching metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching metrics.")

if __name__ == "__main__":
    uvicorn.run("metrics_api:app", host="127.0.0.1", port=8050, reload=True)
