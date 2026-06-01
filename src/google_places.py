"""Google Places API (New) client with two-pass cost optimization.

Strategy:
  1. Cheap Text Search (Enterprise tier) to get candidates
  2. Expensive Place Details (reviews) only for top N places
  Hard cap: never fetch reviews for more than 10 places per search.
"""

import logging
import math
import re
import time

import requests
import streamlit as st

from src.models import Place

logger = logging.getLogger(__name__)

_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
_PLACE_DETAILS_URL = "https://places.googleapis.com/v1/places/{place_id}"

_SEARCH_FIELD_MASK = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.location",
    "places.rating",
    "places.userRatingCount",
    "places.priceLevel",
    "places.types",
    "places.businessStatus",
    "places.googleMapsUri",
])

_REVIEWS_FIELD_MASK = "reviews.text.text,reviews.rating,reviews.originalText.text"

_MAX_RETRIES = 3
_BACKOFF_SECONDS = [1, 2, 4]
_REQUEST_TIMEOUT = 10


def _detect_language(query: str) -> str:
    if re.search(r"[\uAC00-\uD7A3]", query):
        return "ko"
    if re.search(r"[\u3041-\u30FF\u4E00-\u9FFF]", query):
        return "ja"
    return "en"


def _composite_score(rating: float, user_rating_count: int) -> float:
    return rating * math.log(user_rating_count + 1)


def _request_with_retry(
    method: str,
    url: str,
    headers: dict,
    json_body: dict | None = None,
) -> requests.Response | None:
    for attempt in range(_MAX_RETRIES):
        try:
            if method == "POST":
                resp = requests.post(
                    url, headers=headers, json=json_body, timeout=_REQUEST_TIMEOUT
                )
            else:
                resp = requests.get(url, headers=headers, timeout=_REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp
        except Exception as e:
            if attempt < _MAX_RETRIES - 1:
                time.sleep(_BACKOFF_SECONDS[attempt])
                logger.warning(
                    "Request attempt %d failed: %s. Retrying...", attempt + 1, e
                )
            else:
                logger.warning("All %d request attempts failed: %s", _MAX_RETRIES, e)
    return None


def _parse_place(raw: dict) -> Place | None:
    try:
        display_name = raw.get("displayName", {})
        location = raw.get("location", {})
        return Place(
            id=raw.get("id", ""),
            name=display_name.get("text", ""),
            address=raw.get("formattedAddress", ""),
            lat=location.get("latitude", 0.0),
            lng=location.get("longitude", 0.0),
            rating=raw.get("rating", 0.0),
            user_rating_count=raw.get("userRatingCount", 0),
            price_level=raw.get("priceLevel", "UNKNOWN"),
            types=raw.get("types", []),
            business_status=raw.get("businessStatus", "OPERATIONAL"),
            google_maps_uri=raw.get("googleMapsUri", ""),
        )
    except Exception as e:
        logger.warning("Failed to parse place: %s", e)
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def search_places(
    query: str,
    lat: float,
    lng: float,
    radius: int = 5000,
    max_results: int = 20,
    api_key: str = "",
) -> list[Place]:
    """Search places using Google Places API (New) Text Search.

    Uses Enterprise tier FieldMask (no reviews/atmosphere) for cost efficiency.
    Returns places sorted by composite score (rating * log(count + 1)).
    """
    if not api_key:
        logger.warning("No API key provided for search_places")
        return []

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": _SEARCH_FIELD_MASK,
    }

    body: dict = {
        "textQuery": query,
        "locationBias": {
            "circle": {
                "center": {"latitude": lat, "longitude": lng},
                "radius": float(radius),
            }
        },
        "maxResultCount": min(max_results, 20),
        "languageCode": _detect_language(query),
    }

    resp = _request_with_retry("POST", _TEXT_SEARCH_URL, headers, body)
    if resp is None:
        return []

    try:
        data = resp.json()
    except Exception as e:
        logger.warning("Failed to parse search response JSON: %s", e)
        return []

    raw_places = data.get("places", [])

    places: list[Place] = []
    for raw in raw_places:
        place = _parse_place(raw)
        if place and place.business_status == "OPERATIONAL":
            places.append(place)

    places.sort(
        key=lambda p: _composite_score(p.rating, p.user_rating_count),
        reverse=True,
    )

    return places[:max_results]


@st.cache_data(ttl=3600, show_spinner=False)
def get_place_reviews(place_id: str, api_key: str = "") -> list[str]:
    """Fetch reviews for a single place using Place Details (New).

    Returns up to 5 review text strings (Google's limit).
    Prefers originalText over translated text.
    """
    if not api_key:
        logger.warning("No API key provided for get_place_reviews")
        return []

    url = _PLACE_DETAILS_URL.format(place_id=place_id)
    headers = {
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": _REVIEWS_FIELD_MASK,
    }

    resp = _request_with_retry("GET", url, headers)
    if resp is None:
        return []

    try:
        data = resp.json()
    except Exception as e:
        logger.warning("Failed to parse reviews response JSON: %s", e)
        return []

    reviews_data = data.get("reviews", [])
    review_texts: list[str] = []

    for review in reviews_data:
        original = review.get("originalText", {}).get("text", "")
        translated = review.get("text", {}).get("text", "")
        text = original if original else translated
        if text:
            review_texts.append(text)

    return review_texts


def get_top_places_with_reviews(
    query: str,
    lat: float,
    lng: float,
    top_n: int = 10,
    radius: int = 5000,
    api_key: str = "",
) -> list[tuple[Place, list[str]]]:
    """Two-pass strategy: cheap search then expensive review fetch for top N.

    1. Text Search to get candidates (Enterprise tier pricing)
    2. Sort by composite score
    3. Fetch reviews only for top min(top_n, 10) places (hard cap at 10)
    4. Return (Place, reviews) tuples
    """
    if not api_key:
        logger.warning("No API key provided for get_top_places_with_reviews")
        return []

    # Pass 1: cheap search (Enterprise tier)
    places = search_places(
        query=query, lat=lat, lng=lng, radius=radius, api_key=api_key
    )
    if not places:
        return []

    # Pass 2: reviews for top N only (hard cap at 10 to control cost)
    limit = min(top_n, 10)
    top_places = places[:limit]

    results: list[tuple[Place, list[str]]] = []
    for place in top_places:
        reviews = get_place_reviews(place_id=place.id, api_key=api_key)
        results.append((place, reviews))

    return results
