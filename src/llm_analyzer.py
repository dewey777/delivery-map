import json
import logging

import streamlit as st
from openai import OpenAI

from src.models import AnalyzedPlace, Place, ReviewAnalysis

logger = logging.getLogger(__name__)

_MAX_REVIEWS_PER_PLACE = 5
_MAX_RETRIES = 2


def _build_analysis_prompt(place: Place, reviews: list[str]) -> tuple[str, str]:
    system_prompt = """You are a restaurant quality analyst. Analyze Google Maps reviews and output a JSON object with these exact fields:
- overall_score: integer 0-100 (quality score based on reviews)
- sentiment: "positive", "neutral", or "negative"
- is_tourist_trap: boolean
- tourist_trap_signals: list of specific evidence strings from reviews
- local_favorite_signals: list of specific evidence strings from reviews
- summary: 1-2 sentence recommendation IN KOREAN (한국어로 작성)
- recommended_dishes: list of specific dish names mentioned in reviews

TOURIST TRAP INDICATORS:
- Generic short reviews with no specific food mentions
- Reviews focusing on location/photos over food quality
- "overpriced", "not worth it", "tourist prices" mentions
- High proportion of one-time visitors

LOCAL FAVORITE INDICATORS:
- Mentions of repeat visits ("come back every week", "regular spot")
- Specific dish recommendations by name
- Reviews in local language (Japanese/Korean)
- Detailed food descriptions showing genuine appreciation

SCORING RULES:
- Base score from overall sentiment (positive=70, neutral=50, negative=30)
- +15 if strong local favorite signals
- -20 if tourist trap signals detected
- +10 if specific dishes recommended (shows food quality focus)
- Adjust ±5 based on review consistency"""

    reviews_text = "\n---\n".join(reviews[:_MAX_REVIEWS_PER_PLACE])
    user_prompt = (
        f"Place: {place.name}\n"
        f"Rating: {place.rating}\n"
        f"Review count: {place.user_rating_count}\n"
        f"Price level: {place.price_level}\n\n"
        f"Reviews:\n{reviews_text}"
    )

    return system_prompt, user_prompt


def _metadata_only_analysis(place: Place) -> ReviewAnalysis:
    overall_score = min(int(place.rating * 20), 100)

    if place.user_rating_count > 500:
        overall_score = min(overall_score + 5, 100)
    elif place.user_rating_count < 20:
        overall_score = max(overall_score - 10, 0)

    if place.rating >= 4.0:
        sentiment = "positive"
    elif place.rating >= 3.0:
        sentiment = "neutral"
    else:
        sentiment = "negative"

    return ReviewAnalysis(
        overall_score=overall_score,
        sentiment=sentiment,
        is_tourist_trap=False,
        tourist_trap_signals=[],
        local_favorite_signals=[],
        summary=f"{place.name} - 평점 {place.rating}점 ({place.user_rating_count}개 리뷰)",
        recommended_dishes=[],
    )


@st.cache_data(ttl=7200, show_spinner=False)
def analyze_reviews(
    place: Place, reviews: list[str], api_key: str
) -> ReviewAnalysis:
    if not reviews or not api_key:
        return _metadata_only_analysis(place)

    system_prompt, user_prompt = _build_analysis_prompt(place, reviews)
    client = OpenAI(api_key=api_key)

    last_exception: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
            )
            content = response.choices[0].message.content
            data = json.loads(content)
            return ReviewAnalysis(**data)
        except Exception as e:
            last_exception = e
            if attempt < _MAX_RETRIES:
                logger.warning(
                    "LLM analysis attempt %d failed for %s: %s",
                    attempt + 1,
                    place.name,
                    e,
                )
                continue

    logger.warning(
        "All LLM attempts failed for %s, falling back to metadata: %s",
        place.name,
        last_exception,
    )
    return _metadata_only_analysis(place)


def analyze_batch(
    places_with_reviews: list[tuple[Place, list[str]]], api_key: str
) -> list[AnalyzedPlace]:
    results: list[AnalyzedPlace] = []

    for place, reviews in places_with_reviews:
        analysis = analyze_reviews(place, reviews, api_key)
        analyzed = AnalyzedPlace(
            **place.model_dump(),
            analysis=analysis,
            raw_reviews=reviews[:_MAX_REVIEWS_PER_PLACE],
        )
        results.append(analyzed)

    results.sort(key=lambda p: p.analysis.overall_score, reverse=True)
    return results
