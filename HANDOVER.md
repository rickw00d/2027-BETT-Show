# BETT 2027｜第二台 EdgeXpert 交接

2026-12-24 更新。接手點為 GitHub main，**12/31 前完成全部交付**。先讀本頁，再查 [安裝](INSTALL.md)、[實測](DEVELOPMENT_STATUS.md)、[排程](ROADMAP.md)、[展示](classroom/DEMO.md) 和 [效能測試](BENCHMARK.md)。

## 目前狀態

- 第一台 Ubuntu ARM64 已通過 34 項後端測試、19 項版面檢查、英式英文問答及播放、教師核准及指定回傳。印刷體範例一次耗時 17.91 秒，SymPy 找到第 3 行錯誤。真人手寫準確率未確認。
- 兩張 QR Code 均已解碼核對。一支手機關閉行動數據後能載入學生頁，重新開啟 5G 後無法提問。原因未確認。暫行做法為全程連接展示 Wi-Fi 並關閉行動數據，體驗結束再恢復。已加提示及送出失敗保留文字功能，僅以瀏覽器模擬重試。
- 另一次斷線是第一台臨時服務兩小時到期，重啟後取消期限。第一台 bett-qr-test、bett-lan-test 與 18765 僅供臨時測試，沒有隨 Git 搬移。第二台使用正式服務及 8001。兩台同場避免開啟相同名稱的熱點。
- Git 不含 .env、Wi-Fi 密碼、外網憑證、模型權重、執行環境、測試報表及課堂狀態。私人設定留在各主機，禁止提交真實憑證或學生資料。

## 第二台先做

新機在可連外時執行以下命令。已有副本先用 git status -sb 核對並保留變更，乾淨且位於 main 時用 git pull --ff-only origin main 取代 clone。

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show
git rev-parse HEAD
nvidia-smi -L
./install-bett.sh --prepare-only
(cd classroom && .venv/bin/python -m unittest discover -s tests)
./launch-bett.sh --preflight
ip -4 route
```

- [ ] 核對 Ubuntu、GPU、Ollama、qwen2.5vl:7b、SymPy、Jenny 英式語音及 OpenClaw 私人建議功能。記錄首次安裝問題，核對預檢每一項 CHECK。
- [ ] 建立受密碼保護的展示熱點，確認開機自動連線。依 [安裝指南第 3 節](INSTALL.md#3-optional-intranet-and-automatic-startup) 核對網卡、私有子網和防火牆。只在該子網允許學生入口。
- [ ] 在私人 classroom/.env 設定 BOOTH_WIFI_SSID、BOOTH_WIFI_PASSWORD、BOOTH_WIFI_URL（形如 http://10.42.0.1:8001，不加 /m，請換成實際 IP）。保留 PUBLIC_URL=http://127.0.0.1:8001。
- [ ] 執行 `./install-bett.sh --intranet <網卡> <私有子網CIDR>`，替換兩個參數。若提示已有手動服務，待課堂結束再重開機。用 `systemctl --user is-active bett-classroom bett-intranet` 檢查。設定變更後既有程序須在無課堂時重啟才能生效。
- [ ] 本機開啟 http://127.0.0.1:8001/wall 及 http://127.0.0.1:8001/teacher 。確認 /hotspot/status 的 enabled 為 true，手機掃第一碼加入 Wi-Fi、第二碼開啟學生頁。勿公開分享包含 Wi-Fi 密碼的 QR Code。

## 未完成驗收與交付

- [ ] **12/25 手機**：用兩支實體手機分別掃碼，記錄機型、瀏覽器、行動數據開關、載入、提問、串流、Listen、斷線重試。核對主機收到的提問數，找出 5G 問題原因並驗證改善。兩人收件匣須隔離，學生存取教師頁及熱點私密路由須為 403。
- [ ] **12/25 作業**：用學生電腦測 HTTPS 跨機上傳和多份匿名真人手寫，對照原稿、修正轉錄、重新驗算。範例依序為 2(x + 3) = 14、2x + 6 = 14、2x = 20、x = 10。第 3 行應為 2x = 8。教師核准前兩人都不應收到訊息，核准後只有選定者收到原文。重置後舊作業失效。
- [ ] **12/26 效能**：先在第二台跑 `DEVICE=GB10-B bash benchmark-bett.sh 4`，再依 BENCHMARK.md 進行完整比較。兩台各需同版本同設定的新測試，第一台若不可用，明列缺少 A 組，勿以舊批次或筆電數據替代。保留 classroom/reports 下逐筆 CSV、模型版本、實際並行、排隊、首字、完成時間及失敗數。測試單人及混合負載，確認 GPU、功耗、記憶體及等待時間。
- [ ] **12/27 復原**：拔除外網保留熱點，冷開機未登入時用第二台裝置驗證入口，再測桌面啟動、問答、批改、實體喇叭、清除、服務中斷與復原。核對有無其他展示服務占用共用設備。另驗證 Cloudflare HTTPS、場地網路、換碼後舊邀請失效及本機備援。若場地尚不可用，記錄未驗證風險。
- [ ] **12/28 材料**：完成英式英文速查表、3 分鐘及 5 分鐘講稿、匿名範例、常見問題及復原步驟。檢查舊多語影片，按現版更新並離線試播。
- [ ] **12/29 彩排**：使用完整設備走一輪。確認教師摘要正確、OpenClaw 只接收匿名統計且無法自行發布、公開展示無個資。演練降低背景並行、教師手動審閱及離線備援。
- [ ] **12/30 培訓**：業務獨立完成開機、入班、示範、回傳、重置及故障復原。記錄失敗項目並修正。
- [ ] **12/31 凍結**：複測，更新 DEVELOPMENT_STATUS.md，交付驗收版本 SHA、無密鑰設定說明、證據、未解限制、操作指南及備援影片。未實測項目保持未勾選。

接手後每次測試記錄主機、日期、版本、輸入、結果及限制。瀏覽器檢查可設 DEMO_BROWSER=chrome 和 DEMO_TEST_URL；smoke.cjs 只可在空白獨立教室執行，會重置課堂。後續維護需追蹤 Starlette TestClient 的 httpx 棄用警告。
