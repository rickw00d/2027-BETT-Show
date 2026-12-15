# 2027-BETT-Show

跨電腦開發請先看 [交接說明](HANDOVER.md)。另見 [開發規範](AGENTS.md)、[專案背景](PROJECT_CONTEXT.md)、[實測紀錄](DEVELOPMENT_STATUS.md) 與 [展前排程](ROADMAP.md)。

## EdgeXpert 開發接手

在 EdgeXpert 主機上使用 Python 3.11、venv 和已啟動的 Ollama。先在可連網時下載模型與套件。

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show/classroom
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull qwen2.5vl:7b
cp -n .env.ollama.example .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

在主機以獨立瀏覽器工作階段開啟 [Teacher](http://127.0.0.1:8000/teacher) 和 [Student](http://127.0.0.1:8000/m)。學生選 Check my work，勾選教師審閱後上傳匿名作業。教師選取作業，按 Draft with AI，確認內容後再按 Approve and share。對照學生收到的文字。另有 [Wall](http://127.0.0.1:8000/wall) 和 [攝影機站](http://127.0.0.1:8000/station)。

目前筆電已驗證 Ollama 圖片上傳與教師核准回傳，使用手寫字型樣本。OpenClaw 尚未串接。GB10 推論、跨機連線與多人負載待測。28 筆循序請求不可視為 28 人同時推論。

上述指令只開放主機本機。要接學生 PC，請限用隔離展示網路，將 .env 的 PUBLIC_URL 設為學生可達的網址，改用 --host 0.0.0.0。教師端仍限主機本機。遠端攝影機需要 HTTPS。僅使用匿名測試資料。

[操作與測試說明](classroom/DEMO.md) 提供模擬班級及清除資料的方式。classroom/.env.example 與 deploy/start_vllm.sh 屬另一套雙模型部署草案，須先確認 ARM64 映像版本及記憶體配置。
