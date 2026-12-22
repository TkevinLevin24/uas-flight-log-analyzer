"""Deterministic fictional data; coordinates are artificial, not actual flight sites."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import math
from .core import FIELDS


def generate(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    specs = [
        ("DEMO-001", "PILOT-A", "UAS-A", 10, None),
        ("DEMO-002", "PILOT-B", "UAS-B", 15, "low"),
        ("DEMO-003", "PILOT-A", "UAS-B", 12, "gps"),
        ("DEMO-004", "PILOT-C", "UAS-C", 8, "gap"),
        ("DEMO-005", "PILOT-B", "UAS-A", 16, "jump"),
        ("DEMO-006", "PILOT-C", "UAS-C", 14, None),
    ]
    base = datetime(2025, 1, 1, 12, tzinfo=timezone.utc)
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(FIELDS)
        for k, (fid, pilot, aircraft, minutes, anomaly) in enumerate(specs):
            count = minutes * 2
            for i in range(count + 1):
                if anomaly == "gap" and 5 <= i <= 8:
                    continue
                fraction = i / count
                angle = 2 * math.pi * fraction
                altitude = max(0, 45 * math.sin(math.pi * fraction))
                battery = 100 - (85 if anomaly == "low" else 59) * fraction
                if anomaly == "jump" and i == count // 2:
                    battery += 8
                fix = int(not (anomaly == "gps" and 8 <= i <= 10))
                # Fictional points in the ocean; no real mission, person or place is referenced.
                writer.writerow([fid, pilot, aircraft,
                   (base + timedelta(hours=k, seconds=i*30)).isoformat().replace("+00:00", "Z"),
                   round(0.002 * math.sin(angle), 7), round(0.002 * (math.cos(angle)-1), 7),
                   round(altitude, 2), round(0 if i in (0, count) else 3.1 + math.sin(angle), 2),
                   round(battery, 2), fix])
