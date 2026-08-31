"""Deterministic, internally consistent synthetic camera profiles."""
from __future__ import annotations

from dataclasses import dataclass
import random
from fractions import Fraction


@dataclass(frozen=True)
class PhoneProfile:
    brand: str
    model: str
    apertures: tuple[float, ...]
    focal_lengths: tuple[float, ...]
    focal_35mm: tuple[int, ...]
    iso_values: tuple[int, ...]
    exposure_times: tuple[Fraction, ...]
    exposure_program: int = 2
    exposure_mode: int = 0
    metering_mode: int = 5
    flash: int = 0
    white_balance: int = 0
    light_source: int = 1
    sensing_method: int = 2
    scene_type: int = 1
    scene_capture_type: int = 0

    # Singular aliases make the profile pleasant to consume in applications.
    @property
    def make(self) -> str:
        return self.brand

    @property
    def aperture_values(self) -> tuple[float, ...]:
        return self.apertures

    @property
    def iso(self) -> tuple[int, ...]:
        return self.iso_values

    @property
    def exposure_time_values(self) -> tuple[Fraction, ...]:
        return self.exposure_times

    @property
    def focal_length_values(self) -> tuple[float, ...]:
        return self.focal_lengths


@dataclass(frozen=True)
class SyntheticCapture:
    profile: PhoneProfile
    aperture: float
    focal_length: float
    focal_35mm: int
    iso: int
    exposure_time: Fraction
    exposure_program: int
    exposure_mode: int
    metering_mode: int
    flash: int
    white_balance: int
    light_source: int
    sensing_method: int
    scene_type: int
    scene_capture_type: int

    @property
    def make(self) -> str:
        return self.profile.brand

    @property
    def model(self) -> str:
        return self.profile.model


PHONE_PROFILES: tuple[PhoneProfile, ...] = (
    PhoneProfile("Samsung", "SM-S918B", (1.7, 1.8, 2.4), (4.3, 6.3), (24, 70), (50, 100, 200, 400), (Fraction(1, 60), Fraction(1, 120), Fraction(1, 250))),
    PhoneProfile("Xiaomi", "2312DRA50G", (1.6, 1.9, 2.2), (4.1, 6.9), (23, 75), (50, 100, 200, 800), (Fraction(1, 60), Fraction(1, 125), Fraction(1, 500))),
    PhoneProfile("OPPO", "CPH2581", (1.7, 1.8, 2.0), (4.3, 6.5), (24, 70), (50, 100, 200, 400), (Fraction(1, 50), Fraction(1, 100), Fraction(1, 250))),
    PhoneProfile("vivo", "V2324", (1.8, 2.0, 2.4), (4.0, 6.7), (23, 70), (50, 100, 200, 800), (Fraction(1, 60), Fraction(1, 125), Fraction(1, 320))),
    PhoneProfile("realme", "RMX3840", (1.8, 2.0, 2.2), (4.0, 6.8), (24, 72), (50, 100, 400, 800), (Fraction(1, 50), Fraction(1, 100), Fraction(1, 250))),
)


def generate_capture(rng: random.Random | None = None) -> SyntheticCapture:
    rng = rng or random.Random()
    profile = rng.choice(PHONE_PROFILES)
    return SyntheticCapture(
        profile=profile,
        aperture=rng.choice(profile.apertures),
        focal_length=rng.choice(profile.focal_lengths),
        focal_35mm=rng.choice(profile.focal_35mm),
        iso=rng.choice(profile.iso_values),
        exposure_time=rng.choice(profile.exposure_times),
        exposure_program=profile.exposure_program,
        exposure_mode=profile.exposure_mode,
        metering_mode=profile.metering_mode,
        flash=profile.flash,
        white_balance=profile.white_balance,
        light_source=profile.light_source,
        sensing_method=profile.sensing_method,
        scene_type=profile.scene_type,
        scene_capture_type=profile.scene_capture_type,
    )
