import json
import logging
import os
import time
import uuid
from contextvars import ContextVar

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.ml.model_service import fraud_model_service
from app.schemas import (
    FaceVerificationRequest,
    FaceVerificationResponse,
    FraudInferenceRequest,
    FraudInferenceResponse,
)
from app.vision.face_verification import verify_face

# Request-ID context var for log correlation
_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


# Structured JSON log formatter
class _JsonFormatter(logging.Formatter):
    """Emit each log record as a single-line JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": _request_id_ctx.get("-"),
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0] is not None:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


_LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
_handler = logging.StreamHandler()
_handler.setFormatter(_JsonFormatter())
logging.basicConfig(
    level=getattr(logging, _LOG_LEVEL, logging.INFO),
    handlers=[_handler],
)
logger = logging.getLogger("intelligence-service")


# Request-ID middleware
class RequestIdMiddleware(BaseHTTPMiddleware):
    """Extract or generate X-Request-Id for every request."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        _request_id_ctx.set(request_id)

        start = time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Request-Id"] = request_id
        logger.info(
            "http_request method=%s path=%s status=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


# FastAPI application initialization
app = FastAPI(title="SentryPay Nexus Intelligence Service", version="1.0.0")
app.add_middleware(RequestIdMiddleware)


@app.on_event("startup")
def _log_startup() -> None:
    logger.info("Intelligence service starting (log_level=%s)", _LOG_LEVEL)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "intelligence-service"}


@app.post("/v1/inference/fraud", response_model=FraudInferenceResponse)
def infer_fraud(payload: FraudInferenceRequest) -> FraudInferenceResponse:
    try:
        result = fraud_model_service.predict(payload)
        logger.info(
            "inference txn=%s amount=%.2f prob=%.4f fraud=%s reasons=%s",
            payload.transaction_id, payload.amount,
            result.fraud_probability, result.is_fraud, result.risk_reasons,
        )
        return result
    except Exception as error:  # noqa: BLE001
        logger.exception("Inference failed for txn=%s", payload.transaction_id)
        raise HTTPException(status_code=500, detail=f"Inference failed: {error}") from error


@app.post("/v1/vision/verify-face", response_model=FaceVerificationResponse)
def verify_face_endpoint(payload: FaceVerificationRequest) -> FaceVerificationResponse:
    try:
        result = verify_face(payload.probe_image_base64, payload.reference_image_base64)
        return FaceVerificationResponse(
            verified=result.verified,
            similarity_score=result.similarity_score,
            threshold=result.threshold,
        )
    except Exception as error:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Face verification failed: {error}") from error
