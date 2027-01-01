# Research results

NYC 311, 2025, and Bengaluru, 2021–2025. Each borough folder holds `REPORT.md` (tables and figures), the same tables as CSV, and `summary.json` (input hash, split dates, versions).

- `queens/`, `brooklyn/`: leakage-controlled pipeline (`ml.run_research`), experiments E1–E8
- `*/original_protocol_corrected/`: the original experiments (`ml.run_all`, `ml.checks`, `ml.extra`) after the time-window fix, including E9
- `*/paper/`: every result of the breach and duplicate paper with all known errors corrected (`ml.paper`). Use these, not `original_protocol_corrected/`, which fixes only the time windows
- `*/DAILY_REVIEW.md`: what staff would find by checking the riskiest complaints each day (`ml.daily`), E11
- `bengaluru/`: the silent-ward method on 198 Indian wards (`ml.bengaluru`), E10, semi-synthetic. Source data: V. Mathew, Open Database License 1.0
- `small_wards/`: an alert redesigned for small wards (`ml.small_wards`), E12, semi-synthetic, same source data

Sections marked semi-synthetic or synthetic must be described that way wherever they are quoted.
Design and limits: [EXPERIMENTAL_DESIGN.md](../EXPERIMENTAL_DESIGN.md).
