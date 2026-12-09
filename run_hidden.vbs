Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "D:\Antigravity\AI Agent"
WshShell.Run """D:\Antigravity\AI Agent\.venv\Scripts\pythonw.exe"" server.py", 0, False
