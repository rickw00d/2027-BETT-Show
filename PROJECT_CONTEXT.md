# MSI EdgeXpert 教師助手

Bett UK 2027 展示要讓教師親自決定哪些 AI 建議值得採用。觀眾可從同一份代數作業看到 AI 的判斷、老師的修改與學生最後收到的提示。

## 展場流程

1. 一台 EdgeXpert 負責本機推論與教師操作。一至兩台學生 PC 透過隔離區域網路連線。大螢幕只顯示公開統計。
2. 學生在 /m 可以自行詢問 AI tutor，或在 Check my work 勾選教師審閱後上傳匿名作業。/station 是攝影機體驗頁。
3. 教師在 /teacher 選取作業，檢查辨識內容，再使用 Draft with AI。教師可保留、改寫或核准回饋。學生在 From your teacher 查看核准內容。
4. 班級模擬獨立展示。兩台學生 PC 加 28 筆模擬請求是展示情境，亦可用 30 筆模擬搭配 1、2 或 4 個並行請求。/wall 用於公開統計。

## 現行架構

| 元件 | 實作與限制 |
| --- | --- |
| [FastAPI](classroom/app/main.py) | 提問、影像批改與頁面。作業圖片交由視覺模型處理 |
| [教室狀態](classroom/app/room.py) | 暫存作業文字、草稿請求、教師核准與學生收件。單一程序，重啟後狀態消失 |
| [推論介面](classroom/app/llm.py) | OpenAI 相容 API。筆電驗證使用本機 Ollama 與 qwen2.5vl:7b |
| [網頁](classroom/static/) | 教師、學生、攝影機與大螢幕。教師操作限主機本機 |
| [部署草案](classroom/deploy/) | vLLM 雙模型版本仍需確認映像、記憶體與 GB10 相容性 |

OpenClaw 提供私人教學建議與練習題。只接收通過 SymPy 解析的選取作業之匿名計數，沒有發布工具。逐行驗算由 SymPy 處理，教師自行編輯並核准分享。詳見 [操作指南](classroom/DEMO.md)。
