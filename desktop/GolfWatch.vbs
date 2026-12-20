' Golf Watch desktop app: starts the server if it isn't running, then opens Golf Watch in its own window.
Option Explicit
Dim sh, fso, root, http, ok, i, edge
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))

Function Up()
  On Error Resume Next
  Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
  http.setTimeouts 1000, 1000, 1000, 1000
  http.open "GET", "http://localhost:8765/api/settings", False
  http.send
  Up = (Err.Number = 0 And http.status = 200)
  On Error GoTo 0
End Function

Dim url, cloud
url = "http://localhost:8765/"
cloud = fso.GetParentFolderName(WScript.ScriptFullName) & "\server.txt"
If fso.FileExists(cloud) Then
  url = Trim(fso.OpenTextFile(cloud).ReadLine())
ElseIf Not Up() Then
  sh.CurrentDirectory = root
  sh.Run """" & root & "\.venv\Scripts\python.exe"" -m gw serve", 7, False
  sh.Run """" & root & "\.venv\Scripts\python.exe"" -m gw worker", 7, False
  For i = 1 To 40
    WScript.Sleep 500
    If Up() Then Exit For
  Next
End If

edge = sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%") & "\Microsoft\Edge\Application\msedge.exe"
If Not fso.FileExists(edge) Then edge = sh.ExpandEnvironmentStrings("%ProgramFiles%") & "\Microsoft\Edge\Application\msedge.exe"
If fso.FileExists(edge) Then
  sh.Run """" & edge & """ --app=" & url & " --window-size=1440,920 --user-data-dir=""" & root & "\data\desktop-profile""", 1, False
Else
  sh.Run url, 1, False
End If
