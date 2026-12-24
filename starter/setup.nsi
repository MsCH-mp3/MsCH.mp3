; MsCH.mp3 Setup, an ordinary NSIS installer (https://nsis.sourceforge.io). Made by Renderr, GPL-3.0.
; makensis /DVERSION=1.14.210 /DSRC=<folder of pack_app.py> /DICO=<logo.ico> /DOUT=<Setup.exe> setup.nsi
Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 64
Name "MsCH.mp3"
OutFile "${OUT}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\MsCH.mp3"
InstallDirRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\MsCH.mp3" "InstallLocation"
BrandingText "MsCH.mp3 ${VERSION}, open source"
ManifestDPIAware true
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "MsCH.mp3"
VIAddVersionKey "FileDescription" "MsCH.mp3 music player"
VIAddVersionKey "CompanyName" "Renderr"
VIAddVersionKey "LegalCopyright" "Copyright (C) 2026 Renderr, GPL-3.0"
VIAddVersionKey "FileVersion" "${VERSION}.0"
VIAddVersionKey "ProductVersion" "${VERSION}"

!include MUI2.nsh
!include FileFunc.nsh
!include LogicLib.nsh
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\MsCH.mp3"
!define MUI_ICON "${ICO}"
!define MUI_UNICON "${ICO}"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Welcome to MsCH.mp3"
!define MUI_WELCOMEPAGE_TEXT "A music player that you can make your own.$\r$\n$\r$\nIt is installed for you only, no administrator rights are needed. If MsCH.mp3 is already here, it is updated: your playlists and settings stay.$\r$\n$\r$\nPlease close MsCH.mp3 if it is open."
!define PLAYER "$INSTDIR\runtime\pythonw.exe"   ; the official Python, signed; it runs our readable code
!define MUI_FINISHPAGE_RUN "${PLAYER}"
!define MUI_FINISHPAGE_RUN_PARAMETERS "$\"$INSTDIR\app\start.py$\""
!define MUI_FINISHPAGE_RUN_TEXT "Open MsCH.mp3"
!define MUI_FINISHPAGE_LINK "The code is on GitHub"
!define MUI_FINISHPAGE_LINK_LOCATION "https://github.com/AdamStachowskyi/MsCH.mp3"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var Links
Var Before

; a file that is in use cannot be replaced: ask to close the player instead of stopping it by force
!macro WaitClosed UN
Function ${UN}WaitClosed
  StrCpy $1 0
  again:
  IfFileExists "${PLAYER}" 0 free
  ClearErrors
  FileOpen $0 "${PLAYER}" a
  IfErrors busy
  FileClose $0
  Goto free
  busy:
  ${If} ${Silent}
  ${AndIf} $1 < 40   ; (an update from inside the player: it closes in a moment)
    IntOp $1 $1 + 1
    Sleep 500
    Goto again
  ${EndIf}
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "MsCH.mp3 is still open. Close it and press Retry." /SD IDCANCEL IDRETRY again
  SetErrorLevel 3
  Quit
  free:
FunctionEnd
!macroend
!insertmacro WaitClosed ""
!insertmacro WaitClosed "un."

Section "MsCH.mp3"
  Call WaitClosed
  StrCpy $Before 0
  IfFileExists "$INSTDIR\app\start.py" 0 +2
  StrCpy $Before 1
  ${If} $Before == 1   ; (only an older copy of the player is replaced, never a folder of yours with the same name)
    RMDir /r "$INSTDIR\runtime"
    RMDir /r "$INSTDIR\app"
  ${EndIf}
  SetOutPath "$INSTDIR"
  File /r "${SRC}\*.*"
  CreateShortcut "$INSTDIR\MsCH.mp3.lnk" "${PLAYER}" '"$INSTDIR\app\start.py"' "$INSTDIR\logo.ico"   ; (to open it from its own folder)
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ; the voice engine (1 GB, exact lyrics and karaoke), when it lies next to Setup: for a PC without the internet
  IfFileExists "$EXEDIR\AI-Voice-engine.mmdlc" 0 noengine
  DetailPrint "Copying the voice engine"
  CopyFiles /SILENT "$EXEDIR\AI-Voice-engine.mmdlc" "$INSTDIR\add-ons\AI-Voice-engine.mmdlc" 1050000
  noengine:
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/NOLINKS" $R1
  StrCpy $Links 1
  ${IfNot} ${Errors}
    StrCpy $Links 0
  ${EndIf}
  ${If} $Links == 1
  ${AndIf} $Before == 0   ; (an update leaves your shortcuts as they are)
    CreateShortcut "$DESKTOP\MsCH.mp3.lnk" "${PLAYER}" '"$INSTDIR\app\start.py"' "$INSTDIR\logo.ico"
    CreateShortcut "$SMPROGRAMS\MsCH.mp3.lnk" "${PLAYER}" '"$INSTDIR\app\start.py"' "$INSTDIR\logo.ico"
  ${EndIf}
  WriteRegStr HKCU "${KEY}" "DisplayName" "MsCH.mp3"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "Publisher" "Renderr"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\logo.ico"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegStr HKCU "${KEY}" "URLInfoAbout" "https://github.com/AdamStachowskyi/MsCH.mp3"
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
  SectionGetSize 0 $0
  WriteRegDWORD HKCU "${KEY}" "EstimatedSize" $0
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/OPEN" $R1
  ${IfNot} ${Errors}   ; an update from inside the player opens it again
    Exec '"${PLAYER}" "$INSTDIR\app\start.py"'
  ${EndIf}
SectionEnd

Section "Uninstall"
  ; only in a folder where the player really is
  IfFileExists "$INSTDIR\app\start.py" +3 0
  MessageBox MB_OK "MsCH.mp3 is not installed in this folder." /SD IDOK
  Quit
  Call un.WaitClosed
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\dlc"
  RMDir /r "$INSTDIR\add-ons"
  RMDir /r "$INSTDIR\webview_data"
  RMDir /r "$INSTDIR\sep_cache"
  RMDir /r "$INSTDIR\sc_cache"
  RMDir /r "$INSTDIR\karaoke_cache"
  Delete "$INSTDIR\MsCH.mp3.lnk"
  Delete "$INSTDIR\logo.ico"
  Delete "$INSTDIR\mishamp3.log"
  Delete "$INSTDIR\mishamp3.pid"
  Delete "$INSTDIR\Uninstall.exe"
  MessageBox MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION "Delete your playlists and settings too?$\r$\n$\r$\nNo keeps them for the next time. The songs you saved as MP3 are never touched." /SD IDNO IDNO keep
  Delete "$INSTDIR\*.json"
  Delete "$INSTDIR\appicon.ico"
  keep:
  RMDir "$INSTDIR"
  Delete "$DESKTOP\MsCH.mp3.lnk"
  Delete "$SMPROGRAMS\MsCH.mp3.lnk"
  DeleteRegKey HKCU "${KEY}"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "MsCH.mp3"
SectionEnd
