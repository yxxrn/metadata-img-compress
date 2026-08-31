import random
from fractions import Fraction

from imgcompress.synthetic_profiles import PHONE_PROFILES, generate_capture


def test_profiles_cover_required_phone_brands_and_capture_ranges():
    assert {p.brand.casefold() for p in PHONE_PROFILES} >= {"samsung", "xiaomi", "oppo", "vivo", "realme"}
    for seed in range(100):
        capture = generate_capture(random.Random(seed))
        profile = capture.profile
        assert capture.aperture in profile.apertures
        assert capture.focal_length in profile.focal_lengths
        assert capture.focal_35mm in profile.focal_35mm
        assert capture.iso in profile.iso_values
        assert capture.exposure_time in profile.exposure_times
        assert isinstance(capture.exposure_time, Fraction)

