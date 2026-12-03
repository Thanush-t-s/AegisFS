# Windows installation guide

This unsigned Windows x64 installer is for restricted internal demonstration. SmartScreen or Application Control may block it; obtain authorized support rather than changing or bypassing policy. No publisher identity is established by the SHA-256.

The verified installer is `%LOCALAPPDATA%\AegisFS\phase8-release-20261203T180502Z\installer\AegisFS-Setup.exe`; its versioned copy is `AegisFS-Setup-0.4.0-x64.exe`. Build a new, separate staging release with `python packaging/build_installer.py` from the repository root, using the pinned installed desktop dependencies and the accepted Phase 7 directory. The builder verifies the accepted manifest and all 648 files first; it never replaces that directory.

For an interactive install, close all AegisFS instances, then run in PowerShell:

```powershell
& "$env:LOCALAPPDATA\AegisFS\phase8-release-20261203T180502Z\installer\AegisFS-Setup.exe"
```

The one-click installer uses the current-user default `%LOCALAPPDATA%\Programs\AegisFS`; a populated unregistered target is rejected. It creates no shortcut or startup entry, does not launch the application automatically, and the observed dedicated installation did not require elevation. Launch the installed `AegisFS.exe` directly. Install only into an empty or the previously registered AegisFS target; the guard also rejects any running process with either AegisFS executable name, including other profiles. The dedicated test used `/S` with `/D=<absolute-owned-empty-target>` as the last argument, and launched that target's executable with `--user-data-dir=<owned-test-profile>`.

Run `Uninstall AegisFS.exe` from the installation directory to remove the app. Default removal retains Electron user data, normally `%APPDATA%\AegisFS`, or the selected `--user-data-dir` profile. Do not pass an app-data deletion option. The retention test used an isolated, explicitly selected profile, not the user's default profile. Foreign files in the install directory are preserved. Close all AegisFS instances first.

If a file cannot be removed, a message asks you to close the locking application and rerun setup to repair before retrying removal. Some files may already have been removed: removal is not atomic. The uninstaller launches a child and its launcher can return zero even when removal did not complete. A removal error can show a dialog even with `/S`; **unattended uninstall is unsupported**. Verify the files and registration rather than relying on the launcher exit code. Interrupted-install recovery, cross-version upgrade and rollback are not verified.
