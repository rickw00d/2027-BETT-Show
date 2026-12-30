# 30 或 50 名學生同時提問的等待時間

<a id="hybrid-50"></a>
## 12/30 新版隱私提示複測

新版提示詞複測通過。GB10-B 預熱 Qwen2.5-VL 7B（40 槽，2048/512）與 Gemma 4 26B。50 名模擬學生連續提問 882 次，同步依序批改 20 張合成圖。首字、完整回答、照片 P95 為 2.0147、10.8603、8.0137 秒。零失敗，未偵測到思考。1 筆首字超過 5 秒、3 筆回答超過 15 秒，最慢 17.78 秒。獨立轉錄 30/30 相符。直接測本機模型，不含網路、限流、安全層及回答品質。[逐筆時間與摘要](docs/benchmarks/gb10-b-p0-20261230/)

## 2026-12-30 GB10-B 50 人文字與照片混合壓測

Qwen2.5-VL 7B 使用 llama.cpp，Gemma 4 26B 使用 Ollama。每輪 50 名模擬學生同步開始，收到回答後等一秒再問，並逐張批改 20 張合成圖。所有時間為預熱後含模型排隊的 P95 秒數，依各類成功請求排序取第 ⌈0.95 × N⌉ 筆。每輪零失敗、未偵測到思考輸出。

| 槽位 | 批次 / 微批次 | 文字請求 | 首字 ≤5 | 完整回答 ≤15 | 照片 ≤10 | 結果 |
|---:|---:|---:|---:|---:|---:|---|
| 50 | 4096 / 1024 | 710 | 1.09 | 15.82 | 8.84 | 未通過 |
| 48 | 1024 / 256 | 712 | 1.67 | 15.10 | 9.16 | 未通過 |
| 40 | 2048 / 512 | 881 | 1.99 | 9.67 | 7.53 | 通過 |

[比較 CSV](docs/benchmarks/gb10-b-hybrid-20261230/comparison.csv) · [40 槽逐筆資料](docs/benchmarks/gb10-b-hybrid-20261230/mixed.csv)

40 槽完整回答 P95 比 50 槽低 38.9%，首字增加 0.91 秒。最慢回答 15.97 秒，僅一筆超過 15 秒。三輪使用相同提示詞、600 token 生成上限與每槽 8,192 token 上下文。每種配置各測一次，測試環境可用記憶體不同。最後兩輪使用隔離家教端點，尚未測量正式教室安全分類、手機或 Wi-Fi 延遲，也未評分回答品質。40 槽沿用 48 槽輪相同 Gemma 的獨立轉錄成績，30/30 逐行相符，未擅自改對。混測的 20 張照片另行實際送出。仍需真人手寫驗證。

先完成 [混合設定](INSTALL.md#gb10-hybrid-profile)，依 [合成圖指南](docs/LOCAL-MODELS.md#reproducible-simulation-with-dim-lighting-and-crossed-out-writing) 安裝依賴並生成一次種子 20271237 的資料。空堂時在專案根目錄執行，使用新的測試資料夾以免混入舊報表。

```bash
cd classroom
.venv/bin/python -m pip install -r requirements-hybrid.txt
work=$(mktemp -d reports/hybrid50-XXXXXX)
cp -r reports/synthetic-20271237/{photos,truth.csv,synthetic.json} "$work/"
.venv/bin/python hybrid_benchmark.py check --work "$work" --graders gemma4 &&
.venv/bin/python hybrid_benchmark.py run --work "$work" --graders gemma4 --pupils 50 --photos 20
```

此指令使用目前啟用的家教端點，會重新測試獨立轉錄與混合負載。檢查 run 目錄下的 report.md、summary-photos.csv 和 summary-mixed.csv。照片及學生資料留在本機。

## 50 人壓測

在專案根目錄執行。下列第一個指令用相同的 50 題分兩輪測試，第二個指令另開隔離教室驗證同步，不會呼叫模型。

```bash
DEVICE=GB10-B PUPILS=50 bash benchmark-bett.sh 4 50
(cd classroom && .venv/bin/python stress_sync.py)
```

每輪 S01 至 S50 同時送出，應用程式上限分別為 4 和 50，模型端排程由 Ollama 管理。50 人的 P95 為第 48 筆成功時間（全數成功時）。同步測試確認 50 個獨立工作階段加入並提交作業，僅 S25 獲核准和回傳，其他 49 個收件匣維持空白。

現場快速展示可開啟 [Teacher](http://127.0.0.1:8001/teacher) → **Classroom simulation**，設定 **Simulated students** 為 50，按 **Run once**。展示模式由背景工作依序取題，保留真人提問名額，模擬數量與實際連線人數分開顯示。要量測同步送出至首字的時間，請用上述指令。

## 預設 30 人測試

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

## GB10-B 首字延遲驗收

先依 [安裝說明](INSTALL.md#optional-gb10-fast-tutor-for-50-simultaneous-questions) 啟用並等候預熱完成。在展場無其他推論工作時執行。原本的 benchmark-bett.sh 仍測 Ollama。

```bash
cd classroom
export BETT_TUTOR_KEY_FILE="$HOME/.config/bett-classroom/fast-tutor.key"
args=(--device GB10-B-llama --base-url http://127.0.0.1:18181/v1 --model qwen2.5vl:7b --count 50 --parallel 50)
.venv/bin/python run_class_test.py "${args[@]}"
.venv/bin/python run_class_test.py "${args[@]}" --fresh --rounds 3
```

第一組為固定 50 題。第二組每輪更換方程式，輪流指定 primary、secondary 和 sixth。每輪須 50/50 成功，且 p95_ttft_s 不超過 5 秒。從本機 HTTP 送出至首個非空白文字計時，包含排隊，不含服務啟動、手機網路和畫面繪製。首字和完整回覆分開比較。
