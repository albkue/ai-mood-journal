"""
MLClient protocol and implementations (ADR-001).

- HttpMLClient: calls the stateless ml_service over the internal network with
  X-Internal-Token, 10s timeout, and 2 retries on 503 / transport errors.
- InProcessMLClient: transitional fallback (ML_MODE=inprocess) for local dev and
  characterization tests until cutover is complete.
"""
from dataclasses import dataclass
import os
import sys
import time
from typing import Dict, List, Optional, Protocol

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import MLUnavailable


class MLBadResponse(MLUnavailable):
    detail = "ML inference service returned an invalid response"


@dataclass(frozen=True)
class BatchAnalysisResult:
    model_version: str
    results: List[Dict]


REQUIRED_RESULT_KEYS = {
    "emotion",
    "confidence",
    "mood_score",
    "mood_category",
    "dominant_topic",
    "topic_confidence",
    "emotion_distribution",
    "topics_distribution",
}


def _validate_result(item: dict) -> dict:
    if not isinstance(item, dict) or not REQUIRED_RESULT_KEYS.issubset(item.keys()):
        raise MLBadResponse()
    return item


class MLClient(Protocol):
    def analyze_batch(self, texts: List[str]) -> BatchAnalysisResult: ...

    def analyze(self, text: str) -> Dict: ...


class InProcessMLClient:
    """Transitional in-process adapter wrapping ml/services/entry_analyzer.py."""

    def __init__(self, model_version: str = "inprocess@1"):
        self._model_version = model_version

    @staticmethod
    def _ensure_ml_path() -> None:
        for _p in [
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "ml")),
            "/ml",
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml")),
        ]:
            if os.path.exists(_p) and _p not in sys.path:
                sys.path.insert(0, _p)
                break

    def _get_analyzer(self):
        self._ensure_ml_path()
        import services.entry_analyzer as entry_analyzer_module

        return entry_analyzer_module.get_entry_analyzer()

    def analyze(self, text: str) -> Dict:
        raw = self._get_analyzer().analyze(text)
        return _validate_result(raw)

    def analyze_batch(self, texts: List[str]) -> BatchAnalysisResult:
        analyzer = self._get_analyzer()
        results = [_validate_result(analyzer.analyze(t)) for t in texts]
        return BatchAnalysisResult(model_version=self._model_version, results=results)


class HttpMLClient:
    """HTTP client for the separate stateless ml_service container."""

    def __init__(
        self,
        base_url: str,
        internal_token: str = "",
        timeout: float = 10.0,
        max_retries: int = 2,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.internal_token = internal_token
        self.timeout = timeout
        self.max_retries = max_retries
        self._transport = transport

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.internal_token:
            headers["X-Internal-Token"] = self.internal_token
        return headers

    def _post_with_retry(self, path: str, payload: dict) -> dict:
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(
                    base_url=self.base_url,
                    timeout=self.timeout,
                    transport=self._transport,
                ) as client:
                    resp = client.post(path, json=payload, headers=self._headers())
                if resp.status_code == 503:
                    last_exc = MLUnavailable("ML service not ready (503)")
                    if attempt < self.max_retries:
                        time.sleep(0.1 * (2**attempt))
                        continue
                    raise last_exc
                if resp.status_code >= 400:
                    raise MLBadResponse(f"ML service returned HTTP {resp.status_code}")
                data = resp.json()
                if not isinstance(data, dict):
                    raise MLBadResponse()
                return data
            except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(0.1 * (2**attempt))
                    continue
                raise MLUnavailable() from exc
            except ValueError as exc:
                raise MLBadResponse() from exc
        raise MLUnavailable() from last_exc

    def analyze(self, text: str) -> Dict:
        batch = self.analyze_batch([text])
        return batch.results[0]

    def analyze_batch(self, texts: List[str]) -> BatchAnalysisResult:
        if not texts:
            return BatchAnalysisResult(model_version="", results=[])
        data = self._post_with_retry("/v1/analyze/batch", {"texts": texts})
        raw_results = data.get("results")
        model_version = data.get("model_version")
        if not isinstance(raw_results, list) or len(raw_results) != len(texts) or not isinstance(model_version, str):
            raise MLBadResponse()
        validated = [_validate_result(item) for item in raw_results]
        return BatchAnalysisResult(model_version=model_version, results=validated)


def build_ml_client(settings: Optional[Settings] = None) -> MLClient:
    cfg = settings or get_settings()
    if cfg.ml_mode == "http":
        return HttpMLClient(
            base_url=cfg.ml_service_url,
            internal_token=cfg.ml_internal_token,
            timeout=cfg.ml_timeout_seconds,
            max_retries=cfg.ml_max_retries,
        )
    return InProcessMLClient()
