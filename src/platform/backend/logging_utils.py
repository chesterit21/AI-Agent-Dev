# src/platform/core/logging.py
from loguru import logger

logger.add("logs/platform.log", rotation="1 MB", level="INFO")

def get_logger():
    return logger
