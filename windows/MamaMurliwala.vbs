Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
rootDir = fso.GetParentFolderName(scriptDir)

' Start Backend & Frontend silently in background (0 = hidden window)
WshShell.Run "cmd /c """ & scriptDir & "\Start_Servers.bat""", 0, False

' Wait 3 seconds for servers to boot
WScript.Sleep 3000

' Open in Chrome or Edge App Mode (looks like a native Desktop Software window)
chromePath1 = "C:\Program Files\Google\Chrome\Application\chrome.exe"
chromePath2 = "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
edgePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

If fso.FileExists(chromePath1) Then
    WshShell.Run """" & chromePath1 & """ --app=http://localhost:3000", 1, True
ElseIf fso.FileExists(chromePath2) Then
    WshShell.Run """" & chromePath2 & """ --app=http://localhost:3000", 1, True
ElseIf fso.FileExists(edgePath) Then
    WshShell.Run """" & edgePath & """ --app=http://localhost:3000", 1, True
Else
    WshShell.Run "http://localhost:3000", 1, True
End If
