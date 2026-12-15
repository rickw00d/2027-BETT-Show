@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>&1 || goto fail
where ollama.exe >nul 2>&1 || goto fail
python -c "import httpx;httpx.get('http://127.0.0.1:11434/api/version',timeout=2).raise_for_status()" >nul 2>&1
if errorlevel 1 (
  start "Ollama" /min ollama.exe serve
  timeout /t 5 /nobreak >nul
)
ollama.exe show qwen2.5vl:7b >nul 2>&1 || goto fail
python -c "import httpx;assert httpx.get('http://127.0.0.1:8000/api/info',timeout=2).json()['tutor_model']=='qwen2.5vl:7b'" >nul 2>&1
if errorlevel 1 (
  start "Classroom server" /min python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
  timeout /t 4 /nobreak >nul
)
python -c "import httpx;httpx.get('http://127.0.0.1:8000/teacher',timeout=3).raise_for_status()" || goto fail
start "" http://127.0.0.1:8000/teacher
exit /b 0
:fail
echo Check Python, requirements.txt, Ollama, qwen2.5vl:7b and local ports 8000 and 11434.
pause
exit /b 1
