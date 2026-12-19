Option Explicit

' WScript is a GUI subsystem host: it does not allocate a console window.
' Launch PowerShell hidden and propagate the child's exit code to Task Scheduler.
If WScript.Arguments.Count <> 3 Then WScript.Quit 2

Dim shell, command, status
Set shell = CreateObject("WScript.Shell")
command = Quote(WScript.Arguments(0)) & _
    " -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File " & _
    Quote(WScript.Arguments(1)) & " -GitExe " & Quote(WScript.Arguments(2))
status = shell.Run(command, 0, True)
WScript.Quit status

Function Quote(value)
    If InStr(value, Chr(34)) > 0 Then WScript.Quit 2
    Quote = Chr(34) & value & Chr(34)
End Function
