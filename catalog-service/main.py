import os
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List

import jwt
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

SERVICE_NAME = os.getenv("SERVICE_NAME", "catalog-service")
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET environment variable is not set!")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(SERVICE_NAME)

app = FastAPI(
    title=f"StreamVault Catalog Service ({SERVICE_NAME})",
    version="1.0.0"
)

security = HTTPBearer(auto_error=False)

TRACKS: List[Dict[str, Any]] = [
    {"id": "trk-001", "title": "Midnight Drive",
        "artist": "Nova Lane", "type": "track"},
    {"id": "trk-002", "title": "Cloud Echoes",
        "artist": "Signal Bloom", "type": "track"},
    {"id": "trk-003", "title": "Neon Horizon",
        "artist": "Astra Pulse", "type": "track"},
    {"id": "mov-001", "title": "The Last Buffer",
        "director": "L. Kim", "type": "movie"},
    {"id": "mov-002", "title": "Distributed Hearts",
        "director": "M. Rossi", "type": "movie"},
]


def verify_jwt_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization scheme",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload: missing 'sub'",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return username

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid JWT token",
            headers={"WWW-Authenticate": "Bearer"},
        )


@app.get("/")
async def root():
    return {"service": SERVICE_NAME, "message": "Catalog service is running"}


@app.get("/internal/health")
async def internal_health():
    return {
        "service": SERVICE_NAME,
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/catalog/tracks")
async def get_catalog_tracks(username: str = Depends(verify_jwt_token)):
    logger.info("Serving /catalog/tracks for user='%s' via instance='%s'",
                username, SERVICE_NAME)

    return {
        "message": "Catalog data fetched successfully",
        "served_by": SERVICE_NAME,
        "requested_by": username,
        "count": len(TRACKS),
        "items": TRACKS,
    }
