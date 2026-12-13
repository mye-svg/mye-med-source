; Remove MYE_N uninstall registrations that point at an uninstaller file which is
; not there any more, before this installer writes its own.
;
; The fault this closes: an older per-user install registers
;   HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\<name>
; with UninstallString "C:\Users\<u>\AppData\Local\Programs\MYE_N\Uninstall MYE_N.exe".
; If that folder is replaced or removed, the key survives and Windows shows an
; app entry whose Uninstall button answers "Windows cannot find ...".
;
; Two rules, both deliberate:
;   1. Only a key whose DisplayName is exactly MYE_N is considered.
;   2. A key is deleted ONLY when its uninstaller file is absent. A key whose
;      file is present is left untouched, because stripping a working uninstall
;      from a user who has one is a worse fault than the one being fixed.
;
; Runs from preInit, which electron-builder inserts at the start of .onInit, so it
; happens before the generated installer writes its own key.

!include "LogicLib.nsh"

!macro preInit
  Push $0
  Push $1
  Push $2
  Push $3
  Push $4
  Push $5
  Push $6

  StrCpy $0 0                      ; enumerator index

  ${Do}
    StrCpy $1 ""
    EnumRegKey $1 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall" $0
    ${If} $1 == ""
      ${ExitDo}
    ${EndIf}

    StrCpy $2 ""
    ReadRegStr $2 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$1" "DisplayName"

    StrCpy $6 0                    ; 1 = deleted a key at this index
    ${If} $2 == "MYE_N"
      StrCpy $3 ""
      ReadRegStr $3 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$1" "UninstallString"

      ${If} $3 != ""
        ; drop a leading quote
        StrCpy $4 $3 1
        ${If} $4 == '"'
          StrCpy $3 $3 "" 1
        ${EndIf}
        ; keep everything up to the next quote or the end (drops /S and other arguments)
        StrCpy $4 0
        ${Do}
          StrCpy $5 $3 1 $4
          ${If} $5 == ""
          ${OrIf} $5 == '"'
            ${ExitDo}
          ${EndIf}
          IntOp $4 $4 + 1
        ${Loop}
        StrCpy $3 $3 $4

        ${If} $3 != ""
          ${IfNot} ${FileExists} "$3"
            DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\$1"
            StrCpy $6 1
          ${EndIf}
        ${EndIf}
      ${EndIf}
    ${EndIf}

    ; a delete shifts the following keys down, so only advance when nothing was removed
    ${If} $6 == 0
      IntOp $0 $0 + 1
    ${EndIf}
  ${Loop}

  Pop $6
  Pop $5
  Pop $4
  Pop $3
  Pop $2
  Pop $1
  Pop $0
!macroend
