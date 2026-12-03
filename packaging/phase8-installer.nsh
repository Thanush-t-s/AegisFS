; Override electron-builder's process-killing default. Fail closed on lookup errors.
!macro customCheckAppRunning
  !insertmacro nsProcess::FindProcess "AegisFS.exe" $R0
  !insertmacro nsProcess::FindProcess "AegisFS-backend.exe" $R1
  !insertmacro nsProcess::Unload
  ${If} $R0 != 603
  ${OrIf} $R1 != 603
    ${IfNot} ${Silent}
      MessageBox MB_OK|MB_ICONEXCLAMATION "Close all AegisFS windows before installation or removal. No processes were terminated."
    ${EndIf}
    SetErrorLevel 5
    Quit
  ${EndIf}
!macroend

; An existing populated directory is accepted only as this app's registered install.
!macro customInit
  ; NSIS creates $INSTDIR before this hook; distinguish an empty target from a populated one.
  StrCpy $R3 "0"
  ClearErrors
  FindFirst $R1 $R2 "$INSTDIR\*"
  ${If} ${Errors}
    SetErrorLevel 6
    Quit
  ${EndIf}
  phase8_scan_loop:
    StrCmp $R2 "" phase8_scan_done
    StrCmp $R2 "." phase8_scan_next
    StrCmp $R2 ".." phase8_scan_next
    StrCpy $R3 "1"
    Goto phase8_scan_done
  phase8_scan_next:
    FindNext $R1 $R2
    Goto phase8_scan_loop
  phase8_scan_done:
    FindClose $R1
  ${If} $R3 == "1"
    ReadRegStr $R0 HKCU "${INSTALL_REGISTRY_KEY}" InstallLocation
    ${If} $R0 != $INSTDIR
      ${IfNot} ${Silent}
        MessageBox MB_OK|MB_ICONSTOP "The chosen installation directory contains unrelated files. Choose an empty directory."
      ${EndIf}
      SetErrorLevel 6
      Quit
    ${EndIf}
    ${IfNot} ${FileExists} "$INSTDIR\Uninstall AegisFS.exe"
      ${IfNot} ${Silent}
        MessageBox MB_OK|MB_ICONSTOP "The registered installation is incomplete. No files were changed."
      ${EndIf}
      SetErrorLevel 6
      Quit
    ${EndIf}
  ${EndIf}
!macroend
