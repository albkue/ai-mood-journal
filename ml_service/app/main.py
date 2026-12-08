"""
Stateless ML inference service (ADR-001).

Owns model loading and text -> emotion/topic/mood_score inference only.
Must never touch the database or know about users.
Internal network only; authenticated via X-Internal-Token.
"""
import hmac
import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, status

from app.config import Settings, get_settings
from app.schemas import (
    AnalysisResultItem,
    AnalyzeRequest,
    AnalyzeResponse,
    BatchAnalyzeRequest,
    BatchAnalyzeResponse,
    ModelInfo,
    ModelsResponse,
)

# Locate the shared ml/ inference modules (works both locally and in Docker).
for _p in [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml")),
    "/ml",
]:
    if os.path.exists(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
        break

logger = logging.getLogger(__name__)

_analyzer = None
_ready = False


def _load_analyzer(settings: Settings):
    """Instantiate EntryAnalyzer using explicit settings (no global env leakage)."""
    os.environ["EMOTION_PREDICTOR_TYPE"] = settings.emotion_predictor_type
    os.environ["TOPIC_MODELER_TYPE"] = settings.topic_modeler_type
    os.environ["ALLOW_EXTERNAL_LLM"] = "true" if settings.allow_external_llm else "false"
    from services.entry_analyzer import EntryAnalyzer

    return EntryAnalyzer(
        topic_model_type=settings.topic_modeler_type,
        emotion_model_type=settings.emotion_predictor_type,
    )


def get_analyzer():
    global _analyzer, _ready
    if _analyzer is None or not _ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML models are not ready",
        )
    return _analyzer


def set_analyzer_for_tests(analyzer) -> None:
    """Allow tests to inject a deterministic fake analyzer without loading weights."""
    global _analyzer, _ready
    _analyzer = analyzer
    _ready = analyzer is not None


def verify_internal_token(
    x_internal_token: Optional[str] = Header(default=None, alias="X-Internal-Token"),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.internal_token:
        return
    if not x_internal_token or not hmac.compare_digest(x_internal_token, settings.internal_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal token",
        )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _analyzer, _ready
    settings = get_settings()
    if _analyzer is None:
        try:
            _analyzer = _load_analyzer(settings)
            _ready = True
            logger.info("ML models loaded: %s", settings.model_version)
        except Exception:
            _ready = False
            logger.exception("Failed to load ML models on startup")
    yield


app = FastAPI(
    title="Mood Journal ML Inference Service",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/ready")
def ready(settings: Settings = Depends(get_settings)):
    if not _ready or _analyzer is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML models not loaded",
        )
    return {"status": "ready", "model_version": settings.model_version}


@app.get("/v1/models", response_model=ModelsResponse, dependencies=[Depends(verify_internal_token)])
def get_models(settings: Settings = Depends(get_settings)):
    return ModelsResponse(
        emotion=ModelInfo(type=settings.emotion_predictor_type, version=settings.emotion_model_version),
        topic=ModelInfo(type=settings.topic_modeler_type, version=settings.topic_model_version),
        model_version=settings.model_version,
    )


@app.post("/v1/analyze", response_model=AnalyzeResponse, dependencies=[Depends(verify_internal_token)])
def analyze_single(
    req: AnalyzeRequest,
    settings: Settings = Depends(get_settings),
    analyzer=Depends(get_analyzer),
):
    raw = analyzer.analyze(req.text)
    return AnalyzeResponse(**raw, model_version=settings.model_version)


@app.post("/v1/analyze/batch", response_model=BatchAnalyzeResponse, dependencies=[Depends(verify_internal_token)])
def analyze_batch(
    req: BatchAnalyzeRequest,
    settings: Settings = Depends(get_settings),
    analyzer=Depends(get_analyzer),
):
    results = [AnalysisResultItem(**analyzer.analyze(text)) for text in req.texts]
    return BatchAnalyzeResponse(model_version=settings.model_version, results=results)
