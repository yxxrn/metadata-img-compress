import random

from imgcompress.global_locations import GLOBAL_CITY_ANCHORS, random_global_location
from imgcompress.locations import distance_m


def test_global_anchors_cover_multiple_regions_and_legal_coordinates():
    assert len({anchor.region for anchor in GLOBAL_CITY_ANCHORS}) >= 5
    for anchor in GLOBAL_CITY_ANCHORS:
        assert -90 <= anchor.latitude <= 90
        assert -180 <= anchor.longitude <= 180
        assert 0 < anchor.radius_m <= 5_000


def test_generated_global_locations_stay_within_anchor_radius():
    rng = random.Random(20260831)
    for _ in range(500):
        location = random_global_location(rng)
        assert distance_m(
            location.anchor.latitude,
            location.anchor.longitude,
            location.latitude,
            location.longitude,
        ) <= location.anchor.radius_m + 0.01
