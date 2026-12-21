# BETT 教師助手本機彩排

Windows 筆電已安裝 Python 3.11、requirements.txt 套件、Ollama 和 qwen2.5vl:7b 時，雙擊 start_demo.cmd。只開放本機，使用單一伺服器程序。教師控制限同一台主機、同一來源，請勿透過反向代理公開。展示環境使用匿名教材。

1. 開啟 http://127.0.0.1:8000/teacher，按 Student。用兩個獨立分頁測試，避免複製現有分頁的識別碼。
2. 在 Check my work 展開 Type your work，逐行輸入 2(x + 3) = 14、2x + 3 = 14、2x = 11。按 Submit to teacher。拍照時先勾選教師審核，否則只做自我練習。
3. 老師勾選作業。Review selected work 產生僅供教師參考的分析，Draft feedback 產生可編輯的回饋。按 Approve and share 後才會送到所選學生。Ask OpenClaw 另提供教師私密教學建議。
4. Run once 每個模擬學生發送一題，點座位看回答。筆電預設一次只送一筆，模擬與真人統計分開。Stop 可取消尚未完成的工作。/wall 顯示公開統計。
5. Clear class work 清除伺服器暫存的作業、回饋與模擬結果。學生裝置仍須關閉分頁清除本地對話與預覽。展台換人請重設相機。伺服器未提供帳號管理，不適合正式學生資料。

獨立效能記錄：在 classroom 下執行 python run_class_test.py --count 28 --workers 1。CSV 只記錄執行時間、模型和狀態。這是同時建立一批請求再依指定數量送出的測試，不含視覺辨識或網路延遲。workers 上限依 MAX_TUTOR_GENERATIONS 保留一個真人名額，單一名額時共用。確認設定指向真模型再採信結果。

單份作業符合 a(x+b)=c 展開後常數漏乘的指定格式時，採用規則式提示並在教師頁標示。其他題型和多份作業分析仍需老師核對。

EdgeXpert 請依 [安裝指南](../INSTALL.md#internet-mode) 設定專用 Cloudflare Tunnel。三種模式共用一間教室，請只用匿名展示資料。

1. 教師在 HTTPS 的 `/teacher` 登入，開啟 **Settings**。在 **Generate code** 下方找到 **Scan to join**，按 **Show full screen**。這張 QR Code 含有效加入碼，請只向受邀訪客展示。
2. 每位學生用自己的手機相機掃描，開啟瀏覽器後確認加入碼已自動填入，按 **Join class**。若使用外網大螢幕的 QR Code 或 **Copy link**，須手動輸入加入碼。
3. 學生加入後按 **Back to Settings**，切回教師分頁。確認畫面隱私及收件人後才按 **Approve and share**。
4. 換組時按 **Generate code**，再按 **Save classroom code** 並確認。新碼儲存成功後，舊邀請才會失效。只登出學生會保留原加入碼。
5. 展示結束後前往 `/logout` 登出並關閉所有分頁。網路中斷時改用本機或內網網址。

### EdgeXpert 本機版

本機使用 http://127.0.0.1:8001/station、/teacher、/m 和 /wall。更新後重新整理已開啟的頁面。若 YOLO26 再次占用攝影機，先確認使用者服務為 yolo-demo.service，再執行 systemctl --user stop yolo-demo.service，按 Retry camera。展示結束後先關閉攝影機分頁，再按需執行 systemctl --user start yolo-demo.service。

照片由本機視覺模型轉錄，SymPy 獨立驗算單一變數、唯一解的一次方程式。支援括號、整數、分數和小數。每行與上一行比較，最後再代回原式。輸入題目後請逐行寫完整等式。若出現 No independent maths check available，請老師人工複核。手動輸入時首行當作題目，後續從第 1 步計算。教師按 Review selected work 查看私密分析，再按 Draft feedback，核對收件人與文字後才按 Approve and share。

### P0 展示順序

1. 從專案根目錄執行 `./launch-bett.sh`，或在開機服務啟動後開啟 http://127.0.0.1:8001/teacher。啟動器檢查 Ollama 和模型，若 8001 已有教室服務便沿用。需要時開啟 Camera 或 Class display。
2. 以 Student view 輸入匿名方程式並送審。在教師頁勾選經 SymPy 驗算的作業，選 Review selected work 查看出錯步驟。Ask OpenClaw 以三個匿名數量產生私密活動與練習題，不會自動帶入 Your feedback。請先核對內容，確定收件人再按 Approve and share。若助理無法使用，仍可手動編寫。
3. 展開 Classroom simulation，使用 30 位模擬學生、4 個並行請求，按 Run once。兩台真人加入時可改 28。若同時展示拍照，建議先改為 1 個並行請求。按座位查看模擬答案。Stop 會取消未完成請求。
4. Class display 顯示真人及模擬的分開統計。模擬圖線採兩次更新間完成的輸出 token 增量，會隨請求完成呈現波動。平均等待只計已開始的任務。Request p95 排除前端排隊。Model on GPU 是 Ollama 記憶體用量。GPU utilisation 為 nvidia-smi 讀值，N/A 代表未取得。
5. 每輪結束後確認可清除資料再使用 Clear class work。若重開機後 YOLO26 自動啟動，依前節暫停該服務。捷徑不會自行停止其他展示。

## Speaker playback

On Ubuntu, install the system package `libespeak-ng1` for Hindi if missing. Run `./setup-voice.sh` once from the classroom directory with internet access. This installs the Python packages and checks the downloaded Piper files against `voice-models.sha256`. Models in `.bett/voice` stay outside Git. Run `../launch-bett.sh --preflight` to generate a sample in every language before the show.

1. In **Ask the tutor**, select **Reply and playback language**, type a question and choose **Listen** after the response appears. Each reply keeps its original voice when you change languages. Select **Stop** to interrupt it.
2. For maths, select the language before submitting the photo. Select **Listen to hint** when a hint appears.
3. In **Teacher workspace**, choose work and write feedback. **Preview language** controls the teacher’s preview. Automatic detection may struggle with very short or mixed passages. Choose the language manually if necessary. Changing the voice does not translate the text.
4. **Preview aloud** plays the draft on the teacher’s device. Anyone nearby can hear it, so use anonymous demo work. Editing the draft stops playback. Check recipients and choose **Approve and share**. Only the selected students can play that feedback.
5. Students choose **Reply and playback language** or the camera station’s language menu. **Listen to feedback** uses the current student selection, even for an earlier message. When translation is needed, the classroom computer translates the approved text on demand. Compare the labelled AI translation with **Original teacher feedback** if unsure. Changing language stops playback. Select **Listen to feedback** again to hear the new language.

The classroom computer generates audio in memory. Playback uses the output of the device running the page. No microphone is needed. A locally installed browser voice can provide backup if the corresponding service voice fails. Traditional and Simplified Chinese share one Mandarin voice. The Japanese and Hindi voices use different synthesis engines and may sound less natural.

The EdgeXpert uses `MULTILINGUAL_TUTOR_MODEL=qwen3.6:35b-a3b-mtp-q4_K_M` for non-English tutor replies. On another host, set this optional variable in `.env` only if the model is installed. Otherwise the default tutor model handles all languages. The English tutor, simulator and photo grader keep their existing configurations.

### Voice credits

[Piper voice models](https://huggingface.co/rhasspy/piper-voices) include Jenny Dioco (English), Chaowen (Mandarin), Davefx (Spanish), Thorsten (German), Faber (Brazilian Portuguese), [SIWIS](https://datashare.is.ed.ac.uk/handle/10283/2353) (French) and [ClArTTS](https://www.clartts.com/) (Arabic). The SIWIS and ClArTTS datasets use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Japanese uses pyopenjtalk-plus and HTS Voice Mei, © 2009–2013 Nagoya Institute of Technology, released by the MMDAgent Project Team under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Hindi uses eSpeak NG.
