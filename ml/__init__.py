"""Research pipeline for the CivicAI paper.

Two experiments on NYC 311 service requests:
  1. SLA-breach prediction and predictive escalation  (ml.sla_model, ml.escalation)
  2. Duplicate-complaint detection                     (ml.duplicates)

Run everything with:  python -m ml.run_all --data data/nyc311.csv.gz --out results
"""
