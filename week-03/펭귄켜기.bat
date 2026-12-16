@echo off
rem Double-click to start the penguin pet (uses week-03\.venv, no console window).
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0pet.py"
