from typing import Literal

from pydantic import BaseModel, Field


class Place(BaseModel):
    id: str
    name: str
    address: str
    lat: float
    lng: float
    rating: float
    user_rating_count: int
    price_level: str
    types: list[str]
    business_status: str
    google_maps_uri: str


class ReviewAnalysis(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    sentiment: Literal["positive", "neutral", "negative"]
    is_tourist_trap: bool
    tourist_trap_signals: list[str]
    local_favorite_signals: list[str]
    summary: str
    recommended_dishes: list[str]


class AnalyzedPlace(Place):
    analysis: ReviewAnalysis
    raw_reviews: list[str]


class OptimizedRoute(BaseModel):
    places: list[AnalyzedPlace]
    total_distance_km: float
    google_maps_url: str
    estimated_time_minutes: float
