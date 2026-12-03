# Demonstration fallback and troubleshooting

- **Installer blocked:** Respect SmartScreen or organizational Application Control; ask the legitimate administrator. If authorized, use the intact, previously verified unpacked directory. Otherwise show the historical screenshots and documentation; do not bypass controls.
- **Installed app cannot launch:** Check that all installed resources exist and the application is not already open. If authorized use the complete verified unpacked directory; otherwise show historical evidence.
- **Backend unavailable or disconnected:** Open System Diagnostics and report the actual state. Close and reopen the application normally. Do not copy credentials, disable TLS checks or terminate unknown processes.
- **ML unavailable:** Report rules-only operation and the missing model state; do not claim anomaly inference. Use the documented model card and frozen benchmark table as historical evidence.
- **Events delayed:** Confirm Start Monitoring succeeded and the note is inside the displayed disposable folder. Wait and inspect diagnostics for known drops. Never claim no loss or guarantee a particular alert.
- **No incident:** Explain that benign activity need not trigger one. The existing [historical incident screenshot](../frontend/screenshots/phase7-packaged-incident.png) is a previous controlled observation and may be missing on another machine; do not call it live.
- **No internet:** The design is local, but isolated offline verification remains pending. Avoid claiming it has been independently verified offline; use locally stored material if execution is authorized.

Always stop monitoring and close the application normally. Clean-machine, code-signing and external distribution remain separate gates.
