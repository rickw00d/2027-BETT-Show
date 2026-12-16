# 從 Windows 接續到 EdgeXpert

GitHub 同步程式、規範與交接摘要。原本的本機 Codex 對話、模型權重、.env 和執行中的教室狀態不會隨 Git 搬移。

## 取得版本

首次在 EdgeXpert 開發時執行以下兩行。若已複製過，直接進入現有儲存庫。

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show
```

每次換機先檢查目前分支與工作區。若有未提交變更或分支分歧，先保留並比對差異。只有在 main 工作區乾淨時才執行下列更新。

```bash
git status -sb
git pull --ff-only origin main
git log -1 --oneline
```

在 EdgeXpert 的 Codex 開啟這個儲存庫根目錄。新對話可以直接使用下列提示。

> 請讀取 AGENTS.md、PROJECT_CONTEXT.md、DEVELOPMENT_STATUS.md、ROADMAP.md 和 HANDOVER.md。先核對目前版本與主機環境，從第一項未完成的實機驗證接續。請保留教師核准流程，區分筆電與 GB10 數據，將新結果寫回開發紀錄。

## 第一輪實機驗證

1. 依 [安裝指南](INSTALL.md) 安裝並啟動 Ollama 與單一程序的應用程式。若已有 .env，先核對兩個模型端點與設備名稱。不要把密鑰貼進對話。
2. 另開終端機確認模型與服務。/api/info 只顯示設定，推論成功需另做實測。

```bash
ollama list
curl -fsS http://127.0.0.1:8001/api/info
```

3. 在主機開啟教師端與兩個獨立學生瀏覽器工作階段。用 [測試案例](DEVELOPMENT_STATUS.md) 上傳作業。確認教師核准前兩人都未收到訊息，核准後只有指定學生收到完全相符的文字。記錄模型是否正確辨識並指出錯誤步驟。
4. 先測沒有背景負載的操作，再依 [操作指南](classroom/DEMO.md) 測班級模擬。以下命令在 classroom 目錄、已啟用虛擬環境時執行。

```bash
python run_class_test.py --count 28 --workers 1
```

此命令只測獨立模型請求，不含瀏覽器與攝影機。背景並行數受 MAX_TUTOR_GENERATIONS 限制。核對 reports 內的實際 workers 欄位，再解讀結果。

## 交回另一台電腦

更新實測紀錄及未完成項目。用 git status 和 git diff 檢查，明確選擇要提交的檔案。取得推送授權後提交並推送，確認 git rev-parse HEAD 與 git ls-remote origin refs/heads/main 的版本相同。另一台電腦再執行上方更新步驟。
