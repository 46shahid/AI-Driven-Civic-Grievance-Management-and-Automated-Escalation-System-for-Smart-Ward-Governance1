# Research results

NYC 311, 2025. Each borough folder holds `REPORT.md` (tables and figures), the same tables as CSV, and `summary.json` (input hash, split dates, versions).

- `queens/`, `brooklyn/`: leakage-controlled pipeline (`ml.run_research`), experiments E1–E8
- `*/original_protocol_corrected/`: the original experiments (`ml.run_all`, `ml.checks`, `ml.extra`) after the time-window fix, including E9

Sections marked semi-synthetic or synthetic must be described that way wherever they are quoted.
Design and limits: [EXPERIMENTAL_DESIGN.md](../EXPERIMENTAL_DESIGN.md).
