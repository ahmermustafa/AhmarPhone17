' AhmarPhone 17 - Hidden Installer Launcher (v34)
' Setup.exe runs this file, not Install-Full.bat directly.
' A .bat file always opens a black CMD window when it runs - that is the
' CMD window the user saw during install. A .vbs file runs through
' wscript.exe, which shows NO window at all, and it runs the .bat hidden.
' So the install now happens with no CMD window anywhere.
Dim shell, fso, installDir, batPath
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
installDir = fso.GetParentFolderName(WScript.ScriptFullName)
batPath = installDir & "\Install-Full.bat"
If fso.FileExists(batPath) Then
    ' 0 = hidden window, True = wait until the install finishes
    shell.Run """" & batPath & """", 0, True
Else
    MsgBox "Install-Full.bat was not found in " & installDir & ". Please reinstall AhmarPhone 17.", vbCritical, "AhmarPhone 17"
End If
