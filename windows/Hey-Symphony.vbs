' Runs Hey-Symphony.bat without showing a black window. The 0 means hidden.
Set files = CreateObject("Scripting.FileSystemObject")
folder = files.GetParentFolderName(WScript.ScriptFullName)
CreateObject("WScript.Shell").Run """" & folder & "\Hey-Symphony.bat""", 0, False
