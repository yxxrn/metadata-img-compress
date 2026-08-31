"""Shared location types and bounded radial jitter helpers."""
from __future__ import annotations

from dataclasses import dataclass
import math
import random


@dataclass(frozen=True)
class LocationAnchor:
    name: str
    region: str
    latitude: float
    longitude: float
    radius_m: float


@dataclass(frozen=True)
class GeneratedLocation:
    anchor: LocationAnchor
    latitude: float
    longitude: float

    @property
    def name(self) -> str:
        return self.anchor.name

    @property
    def region(self) -> str:
        return self.anchor.region


def distance_m(latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float) -> float:
    radius = 6_371_000.0
    lat1, lat2 = math.radians(latitude_a), math.radians(latitude_b)
    dlat = math.radians(latitude_b - latitude_a)
    dlon = math.radians(longitude_b - longitude_a)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(min(1.0, math.sqrt(h)))


def random_location_from_anchors(
    anchors: tuple[LocationAnchor, ...], rng: random.Random | None = None
) -> GeneratedLocation:
    rng = rng or random.Random()
    anchor = rng.choice(anchors)
    # sqrt makes points uniform by area; a radial distance of zero is valid.
    distance = anchor.radius_m * math.sqrt(rng.random())
    bearing = 2 * math.pi * rng.random()
    angular = distance / 6_371_000.0
    lat = math.radians(anchor.latitude)
    lon = math.radians(anchor.longitude)
    out_lat = math.asin(math.sin(lat) * math.cos(angular) + math.cos(lat) * math.sin(angular) * math.cos(bearing))
    out_lon = lon + math.atan2(math.sin(bearing) * math.sin(angular) * math.cos(lat), math.cos(angular) - math.sin(lat) * math.sin(out_lat))
    return GeneratedLocation(anchor, math.degrees(out_lat), math.degrees(out_lon))
