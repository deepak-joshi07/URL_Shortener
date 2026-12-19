from fastapi import FastAPI
from app.routes import api_router , redirect_router
from app.core.logging_config import configure_logging

configure_logging()

app = FastAPI(title="Short Link API")

app.include_router(api_router)
app.include_router(redirect_router)

@app.get("/health")
def health():
    return {"status": "ok"}
