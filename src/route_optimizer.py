"""TSP-based route optimizer for reordering places by shortest distance."""

import logging
import math

import numpy as np
from python_tsp.heuristics import solve_tsp_simulated_annealing

from src.models import AnalyzedPlace, OptimizedRoute

logger = logging.getLogger(__name__)

MAX_PLACES = 20
EARTH_RADIUS_KM = 6371.0
WALKING_SPEED_KMH = 4.0
DRIVING_SPEED_KMH = 30.0


def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate distance in km between two coordinates using haversine formula."""
    lat1_r, lat2_r = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return EARTH_RADIUS_KM * c


def _build_distance_matrix(places: list[AnalyzedPlace]) -> np.ndarray:
    """Build NxN distance matrix of haversine distances between all places."""
    n = len(places)
    matrix = np.zeros((n, n))

    for i in range(n):
        for j in range(i + 1, n):
            dist = _haversine(places[i].lat, places[i].lng, places[j].lat, places[j].lng)
            matrix[i][j] = dist
            matrix[j][i] = dist

    return matrix


def build_google_maps_url(places: list[AnalyzedPlace], mode: str = "walking") -> str:
    if not places:
        return ""

    waypoints = "/".join(f"{p.lat},{p.lng}" for p in places)
    return f"https://www.google.com/maps/dir/{waypoints}?travelmode={mode}"


def optimize_route(
    places: list[AnalyzedPlace],
    start_lat: float | None = None,
    start_lng: float | None = None,
    mode: str = "walking",
) -> OptimizedRoute:
    if not places:
        return OptimizedRoute(
            places=[],
            total_distance_km=0.0,
            google_maps_url="",
            estimated_time_minutes=0.0,
        )

    if len(places) > MAX_PLACES:
        logger.warning(
            "Received %d places, truncating to top %d by overall_score.",
            len(places),
            MAX_PLACES,
        )
        places = sorted(places, key=lambda p: p.analysis.overall_score, reverse=True)[:MAX_PLACES]

    if len(places) <= 2:
        total_km = 0.0
        if len(places) == 2:
            total_km = _haversine(places[0].lat, places[0].lng, places[1].lat, places[1].lng)

        speed = DRIVING_SPEED_KMH if mode == "driving" else WALKING_SPEED_KMH
        time_minutes = (total_km / speed) * 60

        return OptimizedRoute(
            places=places,
            total_distance_km=total_km,
            google_maps_url=build_google_maps_url(places, mode),
            estimated_time_minutes=time_minutes,
        )

    distance_matrix = _build_distance_matrix(places)
    permutation, _ = solve_tsp_simulated_annealing(distance_matrix)

    optimized_places = [places[i] for i in permutation]

    total_km = 0.0
    for i in range(len(optimized_places) - 1):
        total_km += _haversine(
            optimized_places[i].lat,
            optimized_places[i].lng,
            optimized_places[i + 1].lat,
            optimized_places[i + 1].lng,
        )

    speed = DRIVING_SPEED_KMH if mode == "driving" else WALKING_SPEED_KMH
    time_minutes = (total_km / speed) * 60

    return OptimizedRoute(
        places=optimized_places,
        total_distance_km=total_km,
        google_maps_url=build_google_maps_url(optimized_places, mode),
        estimated_time_minutes=time_minutes,
    )
