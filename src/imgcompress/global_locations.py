"""Curated populated global anchors for offline random GPS fallback."""
from __future__ import annotations

import random

from .locations import GeneratedLocation, LocationAnchor, random_location_from_anchors


GLOBAL_CITY_ANCHORS: tuple[LocationAnchor, ...] = (
    LocationAnchor("Jakarta, Indonesia", "asia", -6.2000, 106.8167, 5_000.0),
    LocationAnchor("Singapore", "asia", 1.3521, 103.8198, 4_000.0),
    LocationAnchor("Tokyo, Japan", "asia", 35.6762, 139.6503, 5_000.0),
    LocationAnchor("Sydney, Australia", "oceania", -33.8688, 151.2093, 5_000.0),
    LocationAnchor("London, United Kingdom", "europe", 51.5074, -0.1278, 5_000.0),
    LocationAnchor("Paris, France", "europe", 48.8566, 2.3522, 5_000.0),
    LocationAnchor("New York, United States", "north-america", 40.7128, -74.0060, 5_000.0),
    LocationAnchor("Mexico City, Mexico", "north-america", 19.4326, -99.1332, 5_000.0),
    LocationAnchor("Sao Paulo, Brazil", "south-america", -23.5505, -46.6333, 5_000.0),
    LocationAnchor("Cape Town, South Africa", "africa", -33.9249, 18.4241, 5_000.0),
)


def random_global_location(rng: random.Random | None = None) -> GeneratedLocation:
    return random_location_from_anchors(GLOBAL_CITY_ANCHORS, rng)
