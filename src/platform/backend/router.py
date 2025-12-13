# src/platform/backend/router.py
from fastapi import APIRouter, Depends
from .auth import verify_token
from .registry import get_agent_list

router = APIRouter()

@router.get("/agents")
async def list_agents(user=Depends(verify_token)):
    agents = get_agent_list()
    return {"available_agents": agents}
