# src/platform/core/auth.py
from fastapi import HTTPException, Header

def verify_token(authorization: str = Header(None)):
    if authorization != "Bearer dev-token":
        raise HTTPException(status_code=401, detail="Unauthorized")
    return {"user": "dev"}
