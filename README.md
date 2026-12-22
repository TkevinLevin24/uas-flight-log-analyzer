# UAS Flight Log Analyzer

A reproducible, offline Python project for exploring recorded unmanned aircraft system (UAS) telemetry. It turns CSV records into validated flight summaries, time by aircraft and pilot, GPS track statistics, data-quality indicators, and an interactive HTML dashboard.

**This repository contains only deterministic synthetic telemetry.** No real flight paths, organizations, pilots, customers, or proprietary datasets are included. All identifiers and coordinates are fictional.

## Demo

```bash
python -m uas_analyzer demo
python -m uas_analyzer analyze data/demo_flights.csv --out output --label "Synthetic demo"
python -m unittest discover -s tests -v
```

Open `output/dashboard.html` in your browser, or double-click `Run Demo.cmd` on Windows. A pre-generated synthetic-only HTML report is also included at [docs/demo.html](docs/demo.html). The report is completely offline: no dependencies, external maps, analytics, servers, or remote calls. Requires Python 3.10+.

### Features

- CSV schema validation: UTC timestamps, finite data, valid coordinate/battery ranges, duplicate sample rejection, pilot/aircraft consistency.
- Flight-time aggregation by aircraft and pilot; elapsed time is inferred from the first and last records.
- GPS path distance via the haversine formula, excluding intervals with absent GPS fix or excessive sample gaps.
- Retrospective flags: low recorded battery, missing GPS fix, telemetry gaps and unexpected battery increases.
- Self-contained interactive dashboard: selectable flight details, searchable table, time bars, track, altitude, battery and flag timeline.
- JSON and spreadsheet-friendly CSV exports; configurable indicator thresholds.
- Reproducible dataset; automated unit and integration tests.

## Example dataset

Six fictional flights (75 recorded minutes total), three pilots and three aircraft. Four flights contain deliberately introduced data-quality events and two are nominal. The generated dataset can be recreated byte for byte with the demo command.

## Input schema

One row per telemetry sample. CSV headers:

| Field | Type / unit |
|---|---|
| flight_id, pilot_id, aircraft_id | Non-empty strings |
| timestamp_utc | ISO 8601 with UTC offset |
| lat_deg, lon_deg | Decimal degrees |
| altitude_m | Meters |
| ground_speed_mps | Meters/second |
| battery_pct | 0–100 percent |
| gps_fix | 1 valid, 0 absent |

Samples are grouped by flight ID and sorted chronologically. Each flight should contain at least two distinct times, a consistent pilot and aircraft. Synthetic tracks are for visualization only and do not represent actual sites.

## Outputs and method

- `output/summary.json`: totals, grouped duration, per-flight metrics and flags, full time series.
- `output/flights.csv`: per-flight summary, without raw coordinates.
- `output/dashboard.html`: offline interactive dashboard (includes raw input telemetry; keep reports private if using real records).

Duration = last recorded timestamp minus first; telemetry coverage is the fraction of time spanned by consecutive valid GPS samples within the gap threshold. Recorded distance sums valid intervals, so missing data can understate actual distance. The indicator defaults (20% battery, 90 seconds gap, 3-point battery increase) are illustrative, not operational or regulatory thresholds. The tool is not for live control, navigation, compliance certification, or airworthiness assessment.

Specify thresholds and a report title:

```bash
python -m uas_analyzer analyze data/demo_flights.csv --low-battery 20 --max-gap-seconds 90 --label "Synthetic demo"
```

## Project structure

```text
uas_analyzer/
  core.py             CSV parsing and metric computation
  demo.py             Synthetic dataset generator
  dashboard.py        Report generation
  dashboard.html      Offline HTML/CSS/JS template
  __main__.py         CLI orchestration
data/demo_flights.csv
tests/test_analyzer.py
.github/workflows/tests.yml
```

The default output directory is gitignored to reduce the risk of publishing private telemetry. Review any dataset and reports before sharing them.

## Roadmap

- Additional CSV adapters and timezone normalization
- Cross-flight trends and anomaly summary
- Optional data anonymization and larger synthetic datasets

## License

Licensed under the [MIT License](LICENSE).
