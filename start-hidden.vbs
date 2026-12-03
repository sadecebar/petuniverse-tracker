Rem Starts start-bot.bat without a window (used at Windows start-up).
CreateObject("WScript.Shell").Run """" & CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName) & "\start-bot.bat""", 0, False
