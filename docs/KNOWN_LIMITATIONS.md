# Known limitations

- Unsigned internal build; Windows reputation or application policy may block execution. No publisher trust is asserted.
- Clean-machine and isolated offline verification are pending; same-host PATH restriction is not a substitute.
- The NSIS uninstaller can leave a partial installation when a file is locked. A modal error may appear even with `/S`, and the asynchronous launcher can return zero on failure. Unattended uninstall, atomic rollback, interrupted installation recovery and cross-version upgrade are unsupported or unverified.
- Existing-instance guard conservatively checks executable names globally, so unrelated same-named processes can prevent setup. Target validation and Windows filesystem operations do not defend against a hostile same-user race; administrator and same-user compromise remain outside the threat model.
- Filesystem observation may lose events upstream; process attribution is probabilistic. The prototype is not guaranteed to detect or stop ransomware. Recovery, backups, automated containment and report export are unsupported.
- Existing inline-script CSP exception remains; full assistive-technology, broader Windows configurations and all failure modes are not certified.
- Full desktop dependency audit reported six moderate transitive build-tool minimatch findings; production desktop and frontend npm audits had zero findings. Python `pip check` passed, but `pip-audit` was unavailable.
- Frozen benchmark results are single-host, include constructed synthetic sessions and canary-feature confounding, and are not real-world malware detection or field false-positive rates. Latency medians use different detected subsets. No verified Phase 5 runtime optimization is claimed.
- Original upstream scikit-learn distribution includes example dataset files. Targeted hygiene scans are not exhaustive proof of absence of every secret or private datum.
