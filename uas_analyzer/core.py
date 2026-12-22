"""Validate and summarize recorded telemetry. All metrics concern past flights."""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

FIELDS = ("flight_id", "pilot_id", "aircraft_id", "timestamp_utc",
          "lat_deg", "lon_deg", "altitude_m", "ground_speed_mps",
          "battery_pct", "gps_fix")


class ValidationError(ValueError):
    """Input violates the documented CSV schema."""


@dataclass(frozen=True)
class Sample:
    flight_id: str
    pilot_id: str
    aircraft_id: str
    timestamp_utc: datetime
    lat_deg: float
    lon_deg: float
    altitude_m: float
    ground_speed_mps: float
    battery_pct: float
    gps_fix: int


def _number(row: dict, field: str, lower: float, upper: float) -> float:
    value = float(row[field])
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"{field} outside [{lower}, {upper}]")
    return value


def read_log(path: Path) -> dict[str, list[Sample]]:
    flights: dict[str, list[Sample]] = defaultdict(list)
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValidationError("Missing or duplicate CSV headers")
        missing = set(FIELDS) - set(reader.fieldnames)
        if missing:
            raise ValidationError("Missing columns: " + ", ".join(sorted(missing)))
        for line, row in enumerate(reader, 2):
            try:
                ids = tuple(row[k].strip() for k in FIELDS[:3])
                if not all(ids):
                    raise ValueError("Flight, pilot and aircraft identifiers must be nonempty")
                t = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
                if t.utcoffset() is None or t.utcoffset().total_seconds() != 0:
                    raise ValueError("timestamp_utc must include UTC offset")
                fix = int(row["gps_fix"])
                if fix not in {0, 1}:
                    raise ValueError("gps_fix must be 0 or 1")
                sample = Sample(*ids, t,
                                _number(row, "lat_deg", -90, 90),
                                _number(row, "lon_deg", -180, 180),
                                _number(row, "altitude_m", -500, 10000),
                                _number(row, "ground_speed_mps", 0, 200),
                                _number(row, "battery_pct", 0, 100), fix)
                key = (sample.flight_id, t)
                if key in seen:
                    raise ValueError("duplicate flight/timestamp pair")
                seen.add(key)
                flights[sample.flight_id].append(sample)
            except (ValueError, TypeError, AttributeError, KeyError) as exc:
                raise ValidationError(f"Line {line}: {exc}") from exc
    if not flights:
        raise ValidationError("No telemetry samples")
    for fid, samples in flights.items():
        samples.sort(key=lambda s: s.timestamp_utc)
        if len(samples) < 2:
            raise ValidationError(f"{fid}: at least two samples required")
        if len({(s.pilot_id, s.aircraft_id) for s in samples}) != 1:
            raise ValidationError(f"{fid}: inconsistent pilot or aircraft")
    return dict(sorted(flights.items()))


def haversine_m(a: Sample, b: Sample) -> float:
    lat1, lat2 = map(math.radians, (a.lat_deg, b.lat_deg))
    dlat = lat2 - lat1
    dlon = math.radians(b.lon_deg - a.lon_deg)
    h = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    return 2 * 6371008.8 * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def analyze(flights: dict[str, list[Sample]], *, low_battery: float = 20,
            max_gap_seconds: float = 90) -> dict:
    """Retrospective quality indicators, not operational flight limits."""
    if not 0 <= low_battery <= 100 or max_gap_seconds <= 0 or not math.isfinite(max_gap_seconds):
        raise ValueError("Invalid indicator thresholds")
    results = []
    by_pilot, by_aircraft = defaultdict(float), defaultdict(float)
    for fid, samples in flights.items():
        first, last = samples[0], samples[-1]
        seconds = (last.timestamp_utc - first.timestamp_utc).total_seconds()
        flags = []
        def flag(code, sample, detail):
            flags.append({"code": code, "timestamp": sample.timestamp_utc.isoformat(),
                          "detail": detail})
        distance = 0.0
        gps_valid_seconds = 0.0
        for idx, s in enumerate(samples):
            prev = samples[idx - 1] if idx else None
            if s.battery_pct < low_battery and (prev is None or prev.battery_pct >= low_battery):
                flag("LOW_BATTERY", s, f"{s.battery_pct:g}% recorded")
            if s.gps_fix == 0 and (prev is None or prev.gps_fix == 1):
                flag("GPS_FIX_LOST", s, "GPS fix absent")
            if prev is not None:
                dt = (s.timestamp_utc - prev.timestamp_utc).total_seconds()
                if dt > max_gap_seconds:
                    flag("SAMPLE_GAP", s, f"{dt:g} seconds between records")
                if s.battery_pct - prev.battery_pct > 3:
                    flag("BATTERY_JUMP", s, f"+{s.battery_pct - prev.battery_pct:g} percentage points")
                if dt <= max_gap_seconds and prev.gps_fix and s.gps_fix:
                    distance += haversine_m(prev, s)
                    gps_valid_seconds += dt
        by_pilot[first.pilot_id] += seconds
        by_aircraft[first.aircraft_id] += seconds
        results.append({
            "flight_id": fid, "pilot_id": first.pilot_id, "aircraft_id": first.aircraft_id,
            "start_utc": first.timestamp_utc.isoformat(), "end_utc": last.timestamp_utc.isoformat(),
            "duration_seconds": seconds, "sample_count": len(samples),
            "recorded_distance_m": round(distance, 2),
            "gps_coverage_pct": round(100 * gps_valid_seconds / seconds, 2),
            "max_altitude_m": round(max(s.altitude_m for s in samples), 2),
            "max_speed_mps": round(max(s.ground_speed_mps for s in samples), 2),
            "min_battery_pct": round(min(s.battery_pct for s in samples), 2),
            "flags": flags,
            "series": [
                {"t_s": (s.timestamp_utc - first.timestamp_utc).total_seconds(),
                 "lat": s.lat_deg, "lon": s.lon_deg, "alt": s.altitude_m,
                 "speed": s.ground_speed_mps, "battery": s.battery_pct, "fix": s.gps_fix}
                for s in samples]
        })
    return {
        "thresholds": {"low_battery_pct": low_battery, "max_gap_seconds": max_gap_seconds},
        "totals": {
            "flights": len(results), "samples": sum(f["sample_count"] for f in results),
            "duration_seconds": sum(f["duration_seconds"] for f in results),
            "recorded_distance_m": round(sum(f["recorded_distance_m"] for f in results), 2),
            "flag_count": sum(len(f["flags"]) for f in results),
            "pilots": len(by_pilot), "aircraft": len(by_aircraft)
        },
        "by_pilot_seconds": dict(sorted(by_pilot.items())),
        "by_aircraft_seconds": dict(sorted(by_aircraft.items())),
        "flights": results
    }
