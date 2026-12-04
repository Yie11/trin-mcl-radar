' Run a .bat with no visible window (for Task Scheduler)
' Usage: wscript.exe hide_run.vbs "E:\path\to\task.bat"
Option Explicit

Dim sh, bat, cmd
Set sh = CreateObject("WScript.Shell")

If WScript.Arguments.Count < 1 Then
  WScript.Quit 2
End If

bat = WScript.Arguments(0)
cmd = "cmd /c """ & bat & """"
' 0 = hidden window, False = do not wait
sh.Run cmd, 0, False
