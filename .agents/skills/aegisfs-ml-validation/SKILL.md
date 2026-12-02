---
name: aegisfs-ml-validation
description: Design, train, evaluate or review AegisFS anomaly models and benchmark datasets with reproducible leakage-resistant methods.
---
# ML validation
Read docs/ML_TRAINING_PLAN.md and docs/BENCHMARK_PLAN.md. Track dataset provenance, feature schema and missingness; separate sessions before fitting preprocessing, tuning and independent testing. Record seeds, dependencies, hashes, model version and thresholds; compare the documented baselines on identical held-out data and analyze false positives. Load only trusted model artifacts. Make model-unavailable fallback explicit.

Never present synthetic trace performance as real-world ransomware accuracy or fabricate results. Add supervised models only with representative labelled data. Acceptance: reproducible artifacts, independent-session metrics and limitations with denominators. Verify split isolation, leakage, repeated training, artifact compatibility, fallback and held-out evaluations; record commands and results.
