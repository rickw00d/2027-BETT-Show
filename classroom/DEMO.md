# BETT 教師助手本機彩排

Windows 筆電已安裝 Python 3.11、requirements.txt 套件、Ollama 和 qwen2.5vl:7b 時，雙擊 start_demo.cmd。只開放本機，使用單一伺服器程序。教師控制限同一台主機、同一來源，請勿透過反向代理公開。展示環境使用匿名教材。

1. 開啟 http://127.0.0.1:8000/teacher，按 Student。用兩個獨立分頁測試，避免複製現有分頁的識別碼。
2. 在 Check my work 展開 Type your work，逐行輸入 2(x + 3) = 14、2x + 3 = 14、2x = 11。按 Submit to teacher。拍照時先勾選教師審核，否則只做自我練習。
3. 老師勾選作業。Review selected work 產生僅供教師參考的分析，Draft with AI 產生可編輯的回饋。按 Approve and share 後才會送到所選學生。現階段由本機模型直接推論，未串接 OpenClaw。
4. Run once 每個模擬學生發送一題，點座位看回答。筆電預設一次只送一筆，模擬與真人統計分開。Stop 可取消尚未完成的工作。/wall 顯示公開統計。
5. Clear class work 清除伺服器暫存的作業、回饋與模擬結果。學生裝置仍須關閉分頁清除本地對話與預覽。展台換人請重設相機。伺服器未提供帳號管理，不適合正式學生資料。

獨立效能記錄：在 classroom 下執行 python run_class_test.py --count 28 --workers 1。CSV 只記錄執行時間、模型和狀態。這是同時建立一批請求再依指定數量送出的測試，不含視覺辨識或網路延遲。workers 上限依 MAX_TUTOR_GENERATIONS 保留一個真人名額，單一名額時共用。確認設定指向真模型再採信結果。

單份作業符合 a(x+b)=c 展開後常數漏乘的指定格式時，採用規則式提示並在教師頁標示。其他題型和多份作業分析仍需老師核對。

EdgeXpert 部署需改用實機模型位址與區域網路可達的 PUBLIC_URL，攝影機若在遠端 PC 需 HTTPS。尚未完成 GB10、多機及斷網驗證。
