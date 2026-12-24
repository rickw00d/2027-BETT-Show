# 30 名學生同時提問的等待時間

每台 EdgeXpert 獨立跑相同測試。請以一般使用者執行，測試期間暫停其他推論工作。第二台全新 Ubuntu 主機可用以下指令安裝。已有專案和環境時，只要在專案根目錄執行 `git pull --ff-only`。

```bash
git clone https://github.com/rickw00d/2027-BETT-Show.git
cd 2027-BETT-Show
bash install-bett.sh --prepare-only
```

以下三種測法擇一。兩台主機請分別用 GB10-A 和 GB10-B 標記。預設使用本機 Ollama、qwen2.5vl:7b、回覆上限 600 tokens。每次先暖機一次，暖機不列入統計。

```bash
# 快速檢查
DEVICE=GB10-B bash benchmark-bett.sh 4
# 每組一輪，依序測試 1、2、4、6、8、12、16、20、30
DEVICE=GB10-B bash benchmark-bett.sh
# 指定並行上限，每組五輪，每輪輪換起始組別
DEVICE=GB10-B ROUNDS=5 bash benchmark-bett.sh 1 2 4 6 8 12 16 20 30
```

每組以同一個訊號放行 30 位模擬學生，透過本機 HTTP 呼叫獨立啟動的教室 /api/tutor。每人提交一題固定英文問題，均從各自送出時計時。包含應用程式排隊、模型端等待與生成，未涵蓋校園網路、瀏覽器繪製或 30 台實體裝置。此測試不更動展場服務或 Ollama 的並行設定。

## 判讀結果

每次執行建立 `classroom/reports/tutor-日期-時間-微秒/`，每組完成即寫入。請保留資料夾並另記主機、Git 版本、Ollama 版本、模型 ID 及已知的 OLLAMA_NUM_PARALLEL。任何一筆失敗，測試跑完會回傳非零狀態。

* **students.csv** 每列是一位學生的一次提問。依 parallel、round、pupil 篩選。send_offset_s 是相對第一人送出的秒數。queue_s 僅計算等待應用程式名額的時間。ttft_s 是從送出到收到首個可見文字的秒數，complete_s 是從送出到收到完成訊號的秒數，兩者都已包含排隊。失敗時看 status 和 elapsed_s。
* **summary.csv** 每列是一組的一輪。parallel 是應用程式上限，peak_active 是實際占用名額的峰值，無法據此判定 GPU 同時生成幾筆。send_span_s 是 30 人送出的時間差。batch_s 從第一人送出算到最後一人結束，含失敗。等待統計僅計成功者，30 人全成功時 P95 是由快到慢第 29 人。
* **questions.csv** 列出 S01 至 S30 對應的匿名題目。模型回覆長度可能不同，請一併比較 tokens。

優先比較每輪都完成 30/30 的設定，再比較 p95_ttft_s、p95_complete_s、max_complete_s 與 batch_s。不要用總時間除以 30 推算個人等待時間。原有 `--workers` 模式仍供舊版教室測試使用，兩者計時方式不同。

在 Ubuntu 複驗完整測試套件可執行 `(cd classroom && .venv/bin/python -m unittest discover -s tests)`。
