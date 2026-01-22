@echo off
chcp 65001 >nul
title AI Assistant Platform
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0.run\start_all.ps1"
if errorlevel 1 pause
