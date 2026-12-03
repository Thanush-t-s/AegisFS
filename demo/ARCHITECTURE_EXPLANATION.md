# Architecture explanation

```mermaid
flowchart LR
    D[App-owned disposable folder] --> W[Windows Watchdog]
    W --> Q[Bounded ingestion and health counters]
    Q --> DB[(SQLite event metadata)]
    Q --> S[Sliding-window signals]
    S --> R[Deterministic rules - default]
    S --> M[Frozen Isolation Forest - experimental]
    R --> I[Read-only incident evidence]
    M --> I
    DB --> API[FastAPI loopback backend]
    I --> API
    API <-->|Capability and pinned per-launch TLS| E[Electron main process]
    E <-->|Named restricted bridge| UI[Sandboxed six-screen interface]
```

The supervisor sends a fresh capability through inherited stdin, pins the child-announced certificate before authenticated requests, and tracks its owned child. The renderer cannot choose filesystem roots or access the credential. Event paths are observations and do not authorize file access. The application exposes a temporary controlled folder, not arbitrary personal directories. Queue loss is counted where detected; upstream loss cannot be ruled out. Same-user/admin compromise and path replacement races remain outside the supported boundary.
