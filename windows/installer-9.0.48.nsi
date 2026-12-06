Unicode true
!include "MUI2.nsh"
!include "FileFunc.nsh"
Name "MYE_N"
BrandingText "MYE_N 9.0.48"
OutFile "/tmp/eb/out6/mye-med-windows-setup-9.0.48.exe"
InstallDir "$LOCALAPPDATA\Programs\MYE_N"
InstallDirRegKey HKCU "Software\MYE_N" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 32
VIProductVersion "9.0.48.0"
VIAddVersionKey "ProductName" "MYE_N"
VIAddVersionKey "FileDescription" "MYE_N Setup"
VIAddVersionKey "FileVersion" "9.0.48"
VIAddVersionKey "ProductVersion" "9.0.48"
VIAddVersionKey "CompanyName" "MYE_N"
!define MUI_ICON "/tmp/eb/res/icon.ico"
!define MUI_UNICON "/tmp/eb/res/icon.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\MYE_N.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Launch MYE_N"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\MYE_N"

Section "MYE_N" SecMain
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "/tmp/wb/win-unpacked/*.*"
  WriteUninstaller "$INSTDIR\Uninstall MYE_N.exe"
  WriteRegStr HKCU "Software\MYE_N" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\MYE_N" "Version" "9.0.48"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "MYE_N"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "9.0.48"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "MYE_N"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\MYE_N.exe,0"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall MYE_N.exe"'
  WriteRegStr HKCU "${UNKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall MYE_N.exe" /S'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" "$0"
  CreateShortCut "$DESKTOP\MYE_N.lnk" "$INSTDIR\MYE_N.exe"
  CreateDirectory "$SMPROGRAMS\MYE_N"
  CreateShortCut "$SMPROGRAMS\MYE_N\MYE_N.lnk" "$INSTDIR\MYE_N.exe"
  CreateShortCut "$SMPROGRAMS\MYE_N\Uninstall MYE_N.lnk" "$INSTDIR\Uninstall MYE_N.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\MYE_N.lnk"
  Delete "$SMPROGRAMS\MYE_N\MYE_N.lnk"
  Delete "$SMPROGRAMS\MYE_N\Uninstall MYE_N.lnk"
  RMDir "$SMPROGRAMS\MYE_N"
  Delete "$INSTDIR\Uninstall MYE_N.exe"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNKEY}"
  DeleteRegKey HKCU "Software\MYE_N"
SectionEnd
