"""Command-line interface."""
import argparse
import csv
import json
from pathlib import Path
from .core import read_log, analyze, ValidationError
from .demo import generate
from .dashboard import write_dashboard


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Offline UAS flight log analyzer")
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="Generate reproducible fictional telemetry")
    demo.add_argument("--output", type=Path, default=Path("data/demo_flights.csv"))
    run = sub.add_parser("analyze", help="Validate telemetry and generate reports")
    run.add_argument("input", type=Path)
    run.add_argument("--out", type=Path, default=Path("output"))
    run.add_argument("--low-battery", type=float, default=20.0)
    run.add_argument("--max-gap-seconds", type=float, default=90.0)
    run.add_argument("--label", default="Local telemetry", help="Report dataset label")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            generate(args.output)
            print(f"Generated synthetic telemetry: {args.output}")
            return 0
        data = analyze(read_log(args.input), low_battery=args.low_battery,
                       max_gap_seconds=args.max_gap_seconds)
        data["dataset_label"] = args.label
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "summary.json").write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
        table = [{k: v for k, v in f.items() if k not in {"series", "flags"}} |
                 {"flag_count": len(f["flags"])} for f in data["flights"]]
        with (args.out / "flights.csv").open("w", newline="", encoding="utf-8") as target:
            writer = csv.DictWriter(target, fieldnames=list(table[0]))
            writer.writeheader()
            # Prefix spreadsheet formula initiators in imported user identifiers.
            def safe(v):
                return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v
            writer.writerows({k: safe(v) for k, v in f.items()} for f in table)
        write_dashboard(args.out / "dashboard.html", data)
        print(json.dumps(data["totals"], indent=2))
        print("Reports saved:", args.out.resolve())
        return 0
    except (OSError, ValidationError, ValueError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
