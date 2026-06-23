import os
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx
import jwt
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

SERVICE_NAME = os.getenv("SERVICE_NAME", "auth-service")
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "30"))

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET environment variable is not set!")

DEMO_USERS = {
    "user1": "pass123",
    "admin": "admin123",
}

SERVICE_HEALTH_URLS = {
    "auth-1": "http://auth-1:8000/internal/health",
    "auth-2": "http://auth-2:8000/internal/health",
    "catalog-1": "http://catalog-1:8000/internal/health",
    "catalog-2": "http://catalog-2:8000/internal/health",
    "stream-1": "http://stream-1:8000/internal/health",
    "stream-2": "http://stream-2:8000/internal/health",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(SERVICE_NAME)


app = FastAPI(
    title="StreamVault Auth Service",
    version="1.0.0",
    description="Authentication service for StreamVault demo"
)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in_minutes: int
    subject: str
    served_by: str


def create_access_token(username: str) -> str:
    expires_at = datetime.now(timezone.utc) + \
        timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": username,
        "exp": expires_at,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


async def fetch_service_health(
    client: httpx.AsyncClient, service_name: str, url: str
) -> Dict[str, Any]:
    try:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
        return {
            "service": service_name,
            "status": data.get("status", "healthy"),
            "details": data,
        }
    except Exception as exc:
        return {
            "service": service_name,
            "status": "unhealthy",
            "details": {
                "error": str(exc),
                "checked_url": url,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }


@app.get("/")
async def root():
    return {"service": SERVICE_NAME, "message": "Auth service is running"}


@app.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest):

    logger.info("Login attempt for username='%s'", payload.username)

    expected_password = DEMO_USERS.get(payload.username)
    if expected_password is None or expected_password != payload.password:
        logger.warning("Invalid login for username='%s'", payload.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_access_token(payload.username)
    logger.info("JWT token issued for username='%s' by instance='%s'",
                payload.username, SERVICE_NAME)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=TOKEN_EXPIRE_MINUTES,
        subject=payload.username,
        served_by=SERVICE_NAME,
    )


@app.get("/internal/health")
async def internal_health():

    return {
        "service": SERVICE_NAME,
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health")
async def aggregate_health():

    timeout = httpx.Timeout(connect=0.5, read=1.5, write=1.0, pool=1.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        results = []
        for service_name, url in SERVICE_HEALTH_URLS.items():
            if service_name == SERVICE_NAME:
                results.append({
                    "service": service_name,
                    "status": "healthy",
                    "details": {
                        "service": SERVICE_NAME,
                        "status": "healthy",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                })
            else:
                result = await fetch_service_health(client, service_name, url)
                results.append(result)

    services = {item["service"]: item for item in results}
    all_healthy = all(item["status"] == "healthy" for item in results)

    return {
        "gateway_health_view": True,
        "overall_status": "healthy" if all_healthy else "degraded",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "responded_by": SERVICE_NAME,
        "services": services,
    }
