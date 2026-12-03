# Judges' questions and answers

**What problem are you solving?** Helping an operator inspect filesystem activity and understand experimental behavioral signals in a controlled local prototype.

**How are you different from Microsoft Defender?** We have not made an independent commercial comparison. Defender is a production security product; AegisFS is an observational research prototype with a narrow disposable-root scope.

**Why behavior?** Aggregated event patterns can add context beyond a single event, but benign workloads can look unusual and hostile activity can evade thresholds.

**Why Isolation Forest?** It provides a bounded anomaly signal trained from benign aggregate observations; its score is experimental and is not a malware probability.

**Why not a CNN or deep learning?** The available controlled data do not justify the complexity or support a representative supervised evaluation.

**Why are rules the default?** They offer explicit signals and known behavior; the small, confounded evaluation does not justify replacing them with ML or hybrid.

**How was ML trained?** The original 32-tree model used 15 aggregate features and controlled benign sessions, with session-separated evaluation. Its fixed threshold was derived from limited validation; it was not retrained for Phase 5.

**How do you handle false alerts?** Show evidence and limitations, measure alerts on controlled benign sessions, and retain operator judgment. The observed 11/27 rules figure is not a population rate.

**What makes the benchmark credible?** Frozen configurations, common inputs, documented session denominators and independent review. It remains small, single-host and synthetic, with known canary confounding and author knowledge.

**Can ransomware evade it?** Yes. No evasion resistance, complete coverage or prevention is established.

**What if events are dropped?** Known queue/processing loss degrades health and is surfaced; loss before the application sees an event is unknown.

**Can you identify the attacking process?** No definitive file-event attribution is established.

**Can it automatically stop ransomware?** No. Automatic containment and process termination are unsupported.

**Can it recover encrypted files?** No. Backup and recovery are unsupported.

**Does it work offline?** It is designed for local operation, but independent isolated offline verification is still pending; do not claim that test passed.

**What if the model fails?** Its status becomes unavailable and deterministic rules remain the operational fallback.

**How is backend authentication protected?** A fresh capability travels through an inherited pipe; the supervisor pins a per-launch TLS certificate before authenticated loopback requests. This does not protect against same-user or administrator compromise.

**Why Electron?** It hosts a local interface with a sandboxed renderer and narrow main-process bridge; it adds runtime size and resource overhead.

**What is the resource overhead?** One instrumented development-host sample had median summed RSS about 533 MB and mean CPU 6.44% of one core; shared pages may be counted twice and background work was uncontrolled. It is not a universal requirement.

**What would production require?** Independent clean-machine and offline testing, code signing, broader representative datasets, hardening of residual CSP and filesystem boundaries, installer/update/rollback validation, security review and operating procedures.

**What is the actual innovation?** A transparent local integration of observational events, explainable rules, experimental anomaly context and evidence-aware investigation. We do not claim novelty or superiority over commercial products.
