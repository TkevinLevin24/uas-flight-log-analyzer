"""Render an offline, self-contained HTML report with no third-party scripts."""
import json
from pathlib import Path


def write_dashboard(path: Path, data: dict) -> None:
    payload = json.dumps(data, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    path.write_text(template.replace("/*__DATA__*/", payload, 1), encoding="utf-8")
