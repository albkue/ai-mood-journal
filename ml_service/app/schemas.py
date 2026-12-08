from typing import Dict, List
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)


class BatchAnalyzeRequest(BaseModel):
    texts: List[str] = Field(min_length=1, max_length=32)

    def model_post_init(self, __context) -> None:
        for i, item in enumerate(self.texts):
            if not item or len(item) > 10_000:
                raise ValueError(f"texts[{i}] must be between 1 and 10000 characters")


class AnalysisResultItem(BaseModel):
    emotion: str
    confidence: float
    emotion_distribution: Dict[str, float]
    mood_score: float
    mood_category: str
    dominant_topic: str
    topic_confidence: float
    topics_distribution: Dict[str, float]


class AnalyzeResponse(AnalysisResultItem):
    model_version: str


class BatchAnalyzeResponse(BaseModel):
    model_version: str
    results: List[AnalysisResultItem]


class ModelInfo(BaseModel):
    type: str
    version: str


class ModelsResponse(BaseModel):
    emotion: ModelInfo
    topic: ModelInfo
    model_version: str
