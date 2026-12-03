# Project summary

AegisFS is a Windows behavioral ransomware-detection research prototype, verified in controlled disposable environments. It observes filesystem metadata, persists bounded event records, displays explainable deterministic assessments and provides an experimental Isolation Forest score. A local authenticated backend serves a sandboxed Electron interface. It is not a production antivirus, a prevention guarantee or a malware-probability estimator.

Rules are the operational default. The 32-tree, 15-feature Isolation Forest is frozen; missing or damaged model data yields an unavailable model and rules-only fallback. Upstream Watchdog loss is unknown, process attribution is not established, and path checks do not defeat adversarial replacement. Backup, recovery, automatic containment and report export are unsupported. Evaluation data and its small, controlled limitations are in [benchmark explanation](BENCHMARK_EXPLANATION.md).

A successful internal installer or same-host test is not proof of clean-machine, isolated offline or externally signed distribution readiness. See [release readiness](../docs/RELEASE_READINESS.md).
