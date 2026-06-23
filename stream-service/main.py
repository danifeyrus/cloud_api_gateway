import os
import logging
from datetime import datetime, timezone

import jwt
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

SERVICE_NAME = os.getenv("SERVICE_NAME", "stream-service")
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
    title=f"StreamVault Stream Service ({SERVICE_NAME})",
    version="1.0.0"
)

security = HTTPBearer(auto_error=False)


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
    return {"service": SERVICE_NAME, "message": "Stream service is running"}


@app.get("/internal/health")
async def internal_health():
    return {
        "service": SERVICE_NAME,
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/stream/{content_id}")
async def stream_content(content_id: str, username: str = Depends(verify_jwt_token)):

    logger.info(
        "Serving /stream/%s for user='%s' via instance='%s'",
        content_id, username, SERVICE_NAME
    )

    return {
        "message": "Mock streaming session created",
        "served_by": SERVICE_NAME,
        "requested_by": username,
        "content_id": content_id,
        "stream_protocol": "HLS",
        "stream_url": f"https://mock.streamvault.local/hls/{content_id}/playlist.m3u8",
        "expires_in_seconds": 120,
        "chunks_preview": [
            f"{content_id}-chunk-001.ts",
            f"{content_id}-chunk-002.ts",
            f"{content_id}-chunk-003.ts",
        ],
    }
