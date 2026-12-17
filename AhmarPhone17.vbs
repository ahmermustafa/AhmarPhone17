' AhmarPhone 17 - VBS Launcher, no console window at all
' A .bat file always flashes a black CMD window when double-clicked.
' A .vbs file does not - it runs completely hidden.
'
' FIXED in v10 (v9 bug): the old launcher only looked for Python 3.12 in one
' folder, then fell back to "pythonw.exe" in PATH. If that was not in PATH,
' it failed SILENTLY - nothing opened and no error was shown.
' This version searches ALL Python versions, uses the py launcher as a
' fallback, writes a log file, and SHOWS an error message instead of
' failing silently. If Python is missing at all, it runs auto_setup.ps1
' which now installs Python 3.12 automatically.
Dim shell, fso, installDir, appPath, pythonw, logPath, logFile
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
installDir = fso.GetParentFolderName(WScript.ScriptFullName)
appPath = installDir & "\app.py"
logPath = shell.ExpandEnvironmentStrings("%TEMP%\AhmarPhone17-launcher.log")

Sub LogLine(msg)
    On Error Resume Next
    Set logFile = fso.OpenTextFile(logPath, 8, True)
    logFile.WriteLine Now & " - " & msg
    logFile.Close
End Sub

LogLine "Launcher started. Install dir: " & installDir

Function FindPythonw()
    Dim versions, v, p, candidates, i
    versions = Array("314", "313", "312", "311", "310", "39")
    For Each v In versions
        p = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%\Programs\Python\Python" & v & "\pythonw.exe")
        If fso.FileExists(p) Then FindPythonw = p : Exit Function
        p = "C:\Python" & v & "\pythonw.exe"
        If fso.FileExists(p) Then FindPythonw = p : Exit Function
        p = shell.ExpandEnvironmentStrings("%ProgramFiles%\Python" & v & "\pythonw.exe")
        If fso.FileExists(p) Then FindPythonw = p : Exit Function
    Next
    ' Last resort: pythonw.exe in PATH
    ' WARNING: "where pythonw.exe" on this PC returns the Microsoft Store stub
    ' C:\Users\lenovo\AppData\Local\Microsoft\WindowsApps\pythonw.exe
    ' That stub is NOT real Python - it only opens the Store and then disappears.
    ' Skip any path containing WindowsApps, and skip 0-byte stubs.
    On Error Resume Next
    Dim wshExec
    Set wshExec = shell.Exec("where pythonw.exe")
    If Err.Number = 0 Then
        Do While Not wshExec.StdOut.AtEndOfStream
            p = Trim(wshExec.StdOut.ReadLine())
            If p <> "" And InStr(p, "WindowsApps") = 0 And fso.FileExists(p) Then
                If fso.GetFile(p).Size > 10000 Then FindPythonw = p : Exit Function
            End If
        Loop
    End If
    On Error GoTo 0
    FindPythonw = ""
End Function

If Not fso.FileExists(appPath) Then
    LogLine "ERROR: app.py not found at " & appPath
    MsgBox "AhmarPhone 17 app file (app.py) was not found in " & installDir & ". Please reinstall AhmarPhone 17.", vbCritical, "AhmarPhone 17"
    WScript.Quit 1
End If

pythonw = FindPythonw()
LogLine "Found pythonw: " & pythonw

If pythonw = "" Then
    LogLine "Python not found. Running auto_setup.ps1 to install Python."
    MsgBox "Python was not found on this PC. Installing Python 3.12 now (26 MB download). Please wait, then the app will open.", vbInformation, "AhmarPhone 17 - Installing Python"
    shell.Run "powershell -NoProfile -ExecutionPolicy Bypass -File """ & installDir & "\auto_setup.ps1""", 1, True
    pythonw = FindPythonw()
    LogLine "After install, pythonw: " & pythonw
    If pythonw = "" Then
        MsgBox "Python could not be installed. Check the log file: " & logPath & " and run auto_setup.ps1 as Administrator.", vbCritical, "AhmarPhone 17"
        WScript.Quit 1
    End If
End If

' v20 ONE-CLICK: forward any arguments (e.g. --auto from Setup.exe)
' to app.py, so the app can install and start the mobile by itself.
Dim args, a
args = ""
For Each a In WScript.Arguments
    args = args & " " & a
Next
On Error Resume Next
shell.Run """" & pythonw & """ """ & appPath & """" & args, 0, False
If Err.Number <> 0 Then
    LogLine "ERROR starting app: " & Err.Description
    MsgBox "AhmarPhone 17 could not start: " & Err.Description & ". Log file: " & logPath, vbCritical, "AhmarPhone 17"
Else
    LogLine "App started OK with " & pythonw
End If
