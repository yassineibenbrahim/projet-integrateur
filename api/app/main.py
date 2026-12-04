from fastapi import FastAPI
from pydantic import BaseModel

from app.config import settings

app = FastAPI(title="MARS API", version=settings.version)


class Health(BaseModel):
    status: str
    service: str
    version: str
    environment: str


@app.get("/health", response_model=Health, tags=["ops"])
def health() -> Health:
    """Liveness check used by the frontend, Docker and the deployment smoke tests."""
    return Health(
        status="ok",
        service="mars-api",
        version=settings.version,
        environment=settings.environment,
    )
