# EdgeXpert Offline AI Classroom(BETT 2027 展場 Demo)

一台 EdgeXpert、拔掉網路線，同時服務整班觀眾的 AI 家教與手寫批改。

| 網址 | 給誰 | 內容 |
|---|---|---|
| `/m` | 觀眾手機(掃 QR) | AI 家教(蘇格拉底式引導)+ 拍照批改 |
| `/station` | 展台批改站(接 USB 俯拍攝影機) | 寫在紙上 → 按空白鍵 → 逐步批改 |
| `/wall` | 大螢幕(1920×1080) | 在線人數、tok/s、記憶體、GPU 等即時數據 |

## 本機開發(不需要 EdgeXpert)

```powershell
pip install -r requirements.txt
python mock_llm.py                     # 假推論伺服器 :8001
python -m uvicorn app.main:app --port 8000
```

開 http://localhost:8000/m、/station、/wall。

## EdgeXpert 部署

1. 出發前(有網路時)：`bash deploy/download_models.sh`
2. `cp .env.example .env`，改 `PUBLIC_URL` 為展場本地網路的固定 IP
3. 修改 `deploy/start_vllm.sh` 中的 `VLLM_IMAGE` tag(**未確認**，見檔頭說明)，然後執行
4. `bash deploy/start_app.sh`
5. 批改站：**在 EdgeXpert 本機瀏覽器開 `http://localhost:8000/station`**。瀏覽器只允許 localhost 或 HTTPS 使用攝影機；觀眾手機用「拍照上傳」，不受此限。

## 設計重點

- **隱私**：照片只在記憶體中轉給模型，不存檔、不記錄；session 只存在伺服器記憶體。
- **安全**：`app/safety.py` 有自我傷害、不當內容、越獄三類規則式過濾，系統提示詞也限制在適齡內容。正式上線前建議再加安全分類模型。
- **並發**：`MAX_TUTOR_GENERATIONS` 超過就排隊，手機會顯示排隊中。預設值來自 `../capacity/concurrency_calc.py` 的估算，需實機壓測後調整。
- **離線**：前端不載入任何 CDN 或外部字型。

## 待辦

- [ ] 實機驗證 vLLM 映像、兩個模型同時常駐的記憶體配置
- [ ] 實機壓測，調整並發上限
- [ ] 用真實手寫照片調整批改提示詞(不同光線、筆跡)
- [ ] 準備題目卡、備案影片
- [ ] 對外素材送 MSI AD CHECK 審查
