from fastapi import FastAPI
from src.platform.backend import router as core_router

app = FastAPI(title="Agent AI Platform")

# register routes
app.include_router(core_router.router, prefix="/api")
