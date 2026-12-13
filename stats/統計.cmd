@echo off
chcp 65001 >nul
py -3 -X utf8 "%~dp0run_stats.py"
start "" notepad "%~dp0report.txt"
