@echo off
title Nexora POS Mall & Shop Edition Server
echo Starting Nexora POS Server on http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
pause
