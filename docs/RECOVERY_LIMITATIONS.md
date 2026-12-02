# Recovery limitations

No active snapshot storage, file-integrity verification, recovery, recovery demonstration or recovery benchmark is implemented in Phase 3A. Existing backup and recovery records are metadata only, not proof that any bytes exist or that recovery is possible. Monitoring events confer no authorization to read or write files. No claim of protection, rollback, file-loss prevention or production security is made.

The unsupported operations are blocked by the absence of verified Windows handle-relative containment, not by lack of a detector score. The existing fixture boundary does not defeat adversarial path replacement or hard links. A future implementation requires a separately reviewed security design and actual Windows negative tests before enabling active operations. Privilege-dependent symbolic link tests may remain unavailable; no OS security settings should be changed to make them pass.
