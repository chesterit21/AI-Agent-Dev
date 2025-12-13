# src/platform/backend/metrics_query.py
import sqlite3
import json
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = "resource_metrics.db"

def query_metrics(event_type=None, start_time=None, end_time=None, limit=100):
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        query = """
        SELECT timestamp, cpu_percent,
               ram_used_mb, ram_total_mb, ram_percent,
               disk_read_mb, disk_write_mb,
               gpu_name, gpu_memory_total, gpu_memory_used, gpu_utilization,
               event_type
        FROM metrics
        WHERE 1=1
        """
        params = []

        if event_type:
            query += " AND event_type = ?"
            params.append(event_type)

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cur.execute(query, tuple(params))
        rows = cur.fetchall()
        conn.close()

        # format ke JSON
        metrics = []
        for r in rows:
            metrics.append({
                "timestamp": r[0],
                "cpu_percent": r[1],
                "ram": {
                    "used_mb": r[2],
                    "total_mb": r[3],
                    "percent": r[4],
                },
                "disk_io": {
                    "read_mb": r[5],
                    "write_mb": r[6],
                },
                "gpu": {
                    "name": r[7],
                    "memory_total": r[8],
                    "memory_used": r[9],
                    "utilization": r[10],
                },
                "event_type": r[11]
            })

        return metrics
    except sqlite3.Error as e:
        logger.error(f"Database error in query_metrics: {e}", exc_info=True)
        return [] # Return empty list on error
    except Exception as e:
        logger.error(f"An unexpected error occurred in query_metrics: {e}", exc_info=True)
        return [] # Return empty list on error

if __name__ == "__main__":
    # contoh query: last 10 warning events
    result = query_metrics(event_type="warning", limit=10)
    print(json.dumps(result, indent=2))
