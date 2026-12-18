# AI Usage Log — HW3 Mini-Thesis

- **研究主題**：自由文本 CoT 與不同欄位順序 JSON 輸出對 LLM 數學推理（GSM8K）的影響
- **使用工具**：Gemini（對話式 AI 輔助）
- **記錄原則**：依開發階段整理「AI 協助內容、出現的問題／限制、人工驗證與解決方式」，作為後續撰寫 AI Usage Statement 與 AI Usage Reflection 的依據。

## 總覽

| 階段 | AI 主要協助 | 關鍵問題與限制 | 人工處置結果 |
| :--- | :--- | :--- | :--- |
| 1. 選題與實驗規劃 | 拆解評分標準、收斂研究問題與變因指標 | 初期建議偏向概念敘述，較難直接落實成程式 | 聚焦單一可驗證的格式順序比較，並確立 MVP 先跑後擴策略 |
| 2. 環境建置與資料集確認 | 提供 Conda 環境指令、套件清單與 API 申請流程 | 搜尋資料集易混淆 Models/Datasets；建議的除錯指令依賴未安裝套件 | 確認使用 `openai/gsm8k` dataset，改用內建 `http.client` 診斷 |
| 3. 腳本開發與 API 串接除錯 | 產生 `run_experiment.py` 核心架構（parser、重試、斷點續跑） | 錯誤訊息被隱藏、`base_url` 格式異常、舊環境變數覆蓋、模型 503 與 `seed` 參數不相容 | 逐層隔離網路／認證／參數問題，完成修正並穩定執行實驗 |
| 4. 論文骨架建立 | 依官方 arXiv 單欄模板改寫成 `main.tex` 初稿骨架 | 需避免誤用非指定模板；原範例檔含冗餘元素與缺檔引用 | 確定採用 `arxiv.sty` 單欄格式，移除範例元件並標註文獻待核對 |
| 5. 20 題試跑分析與擴大實驗 | 自動化統計檢定、隱藏 Token 差值分析、錯誤案例萃取與指標解說 | `reasoning_tokens` 欄位全空、延遲受單一離群值拉高、`N=20` 檢定力不足、續跑可能覆蓋舊檔與鎖檔 | 改用差值推導隱藏 Token、並陳中位數、人工檢視 3 筆錯題並先備份再續跑 100 題 |
| 6. 文獻核對與 LaTeX 模板審校 | 比對原始 PDF 核對 BibTeX 欄位、盤點 `template.tex` 待修改項目與引用索引 | 預印本 `@misc` 與正式會議格式取捨；`unsrtnat` 可能將標題強制轉小寫 | 確認維持網站匯出之 `@misc` 格式、補上信箱與佔位清單，待實驗數據齊全後定稿 |
| 7. 跨模型擴展與論證深化 | 規劃 Groq/Ollama 對接、產出 `analyze_and_plot.py` 腳本與 Discussion 草稿、規劃簡報與錄影 | `gemini-3.8-flash` 觸發 HTTP 429 限流中斷；誤將系統環境變數 `GROQ_API_KEY` 當成 xAI Grok；`llama-3.3-70b-versatile` 回傳 404 | 保留已完成的 15/60 筆紀錄、盤點 Groq 可用清單改選 `qwen/qwen3.8-27b`，並同步安裝 Ollama 準備本機 `llama3.1:8b` 對照組 |
| 8. 本機 Ollama 除錯與實驗矩陣定案 | 協助擴充 `--provider ollama` 並診斷 GPU 滿載卡死原因，提出 `max_tokens: 1024` 截斷上限與收斂建議 | 首次執行 `llama3.1:8b` 無輸出卡住 10 分鐘（重複輸出迴圈撞滿 4096 context）；`qwen/qwen3.8-27b` 受限於 Groq 免費額度（100 RPD） | 以 `ollama ps`/`nvidia-smi` 確認 GPU 正常後加上 `max_tokens: 1024`，完成 Llama $N=100$ 實測；考量時程拍板「3 模型 $N=20$ + 2 模型 $N=100$」定案 |
| 9. 圖表優化、LaTeX 除錯與論文定稿 | 更新 `analyze_and_plot.py` 自動產出雙圖與錯題稽核檔；撰寫 `README.md` 與論文全文初稿，並審校 PDF | 數值標籤壓到虛線格線、`csvsimple` 讀取含換行/底線的 CSV 報錯；轉寫靜態表格時誤填 Gemini $N=100$ 舊數據且 Table 1 貼錯行 | 拉高 Y 軸並加白底框優化圖表；改用標準 `tabular` 並逐格人工核對 `summary_*.csv` 修正數據與文法，完成最終 PDF（`112502010_HW3_Report.pdf`）與 GitHub 推送準備 |
---

## 階段一：選題收斂與實驗規劃

- **AI 協助內容**
  - 整理作業繳交項目與評分權重，篩選出免訓練、可透過推論快速驗證的 LLM 實證研究方向。
  - 協助定義自變因（`free_text`、`json_reason_first`、`json_answer_first`）、控制變因與評估指標（Strict Accuracy、Any-Extract Accuracy、Format Compliance、Raw JSON Rate、Key-Order Obedience、Token 消耗與延遲）。
- **遇到的問題**
  - 初期給出的方向（Empirical Recipe 與現象發現）偏向抽象描述，不容易直接對應到實際操作步驟。
  - 尚未完整考量 API 免費層級速率限制對題數與多模型對照的影響。
- **解決方式**
  - 要求 AI 將抽象方向收斂為單一可執行的實驗假設與最小可行版本（先以 20 題試跑確認差異，再擴展至更多題目）。
  - 設計固定 `seed=42` 的資料集打亂抽樣順序，使小樣本試跑結果可以直接續跑放大，避免重複消耗 API 額度；並將統計檢定、解題步數分層與錯誤分析列為後續擴充項目。

## 階段二：實驗環境建置與資料集確認

- **AI 協助內容**
  - 建議以 Python 3.11 建立獨立 Anaconda 虛擬環境 `hw3_llm`，並列出所需套件（`openai`、`datasets`、`python-dotenv`、`pandas`）及 `.env`、`.gitignore` 資安設定。
  - 整理透過 Google AI Studio 申請 Gemini API Key 的步驟與 OpenAI 相容端點呼叫方式。
- **遇到的問題**
  - 在 Hugging Face 搜尋 `openai/gsm8k` 時，結果同時出現他人微調的 Models 與原始 Datasets，容易點錯。
  - 進入除錯階段時，AI 建議以 `httpx` 指令檢視 API 原始回應，但當前虛擬環境並未安裝 `httpx`，直接執行出現 `ModuleNotFoundError`。
- **解決方式**
  - 人工核對分類後確認選用 Datasets 區塊下的 `openai/gsm8k`，並改由 Python `datasets` 套件自動載入資料，省略手動下載。
  - 改用 Python 內建標準庫 `http.client` 發送請求並印出完整 HTTP 狀態碼與回應本文，不額外安裝非必要套件。

## 階段三：實驗腳本開發與 API 串接除錯

- **AI 協助內容**
  - 快速產生完整的實驗腳本 `run_experiment.py`，包含三組 Prompt 模板、JSON 與 Markdown 圍欄解析、Regex fallback、`429`/`503` 指數退避重試機制、JSONL 即時存檔與斷點續跑，以及自動匯總 CSV 與輸出 `config_*.json`。
  - *效益*：省去從頭手寫格式解析器、錯誤重試與可重現性紀錄機制的大量工程時間。
- **遇到的問題與解決方式**
  1. **出現 `APIConnectionError` 且未顯示底層原因**
     - **問題**：腳本重試訊息只印出例外類型名稱，無法判斷是網路問題、憑證問題還是網址錯誤。
     - **解決**：先以 `curl -I` 確認能連到 Google 伺服器，再比對單行測試與腳本差異（以 `findstr` 檢查），發現複製貼上時 `base_url` 被轉成 Markdown 超連結格式 `[url](url)`。將 `base_url` 還原為純文字網址後排除連線失敗。
  2. **API 回傳 `HTTP 400: Please pass a valid API key`**
     - **問題**：以 `http.client` 讀取原始錯誤訊息後發現驗證失敗；透過 `dotenv.find_dotenv()` 比對環境變數，確認 Windows 系統環境變數殘留一組舊金鑰（39 碼），而 `load_dotenv()` 預設不覆蓋既有變數，導致 `.env` 中的新金鑰（53 碼）未被讀取。
     - **解決**：將腳本改為 `load_dotenv(override=True)` 並清除舊的暫存環境變數，改打 Gemini 原生 `/v1beta/models` 端點確認回傳 `HTTP 200`。
  3. **大型模型回傳 `HTTP 503` 暫時過載**
     - **問題**：實測 `gemini-4-hydrogen` 與 `gemini-3.8-flash` 皆出現伺服器過載（HTTP 503），無法穩定啟動實驗。
     - **解決**：改以可穩定回應的 `gemini-3.5-flash-lite` 先行完成試跑，修正後順利完成 20 題試跑並即時寫入 `raw_*.jsonl`。
  4. **OpenAI 相容端點不支援 `seed` 參數（`HTTP 400: Unknown name "seed"`）**
     - **問題**：AI 初版腳本預設將 `seed=42` 併入 API 請求內容，但該端點拒絕未知欄位 `seed`。
     - **解決**：執行時加上 `--no-seed` 旗標關閉 API 層級 `seed`，僅保留資料集抽樣 `seed=42`、解碼設定 `temperature=0.0` 與 `reasoning_effort=low`，並讓 `config_*.json` 自動記錄 `pass_seed: false`；修正後順利開始執行並即時寫入 `raw_*.jsonl`。

## 階段四：論文格式與 MVP 骨架建立

- **AI 協助內容**
  - 將課程指定的 Overleaf `arxiv` 單欄模板轉換為符合實驗設計的 `main.tex` 初稿骨架（涵蓋 `Abstract`、`Introduction`、`Related Work`、`Method`、`Experiments`、`Limitations`、`Conclusion` 與 `AI Usage Statement`）。
  - 協助撰寫評估指標公式、三組 Prompt 原文區塊與空白佔位表格（`booktabs`），避免在實驗尚未完成前填入假數據。
- **遇到的問題**
  - 初期考慮沿用較熟悉的 IEEE 格式，但不符合課程規定的單欄 arXiv 模板要求。
  - 原始 `template.tex` 包含範例用的 `lipsum`、`orcid.pdf` 圖檔引用與假作者資料，若直接套用可能造成缺檔編譯錯誤或殘留無關內容。
  - 論文內文需要引用多篇關鍵文獻，不能直接採用 AI 憑記憶產生的 BibTeX 欄位（有編造頁碼或會議名稱的風險）。
- **解決方式**
  - 確認規範後直接採用課程指定的 `arxiv.sty` 單欄模板。
  - 移除範例圖片與假作者欄位、補齊 `\usepackage{amsmath}`，並保留 `references.bib` 中的引用鍵清單，待後續從官方來源（arXiv / Google Scholar / ACL Anthology）手動核對原始 BibTeX。

## 階段五：20 題試跑結果分析與擴大實驗準備

- **AI 協助內容**
- 讀取 20 題試跑的 `results_*.csv` 與 `summary_*.csv`，自動計算配對統計檢定（精確 McNemar 檢定、Wilcoxon 符號秩檢定、Wilson 95% 信賴區間）、補算隱藏 Token 差值、比對格式合規率與延遲分佈，並篩選出全部錯題的原始回覆。
- 解說 `summary_*.csv` 各欄位定義、空值原因與 `--limit 100` 的斷點續跑覆蓋機制，協助確認擴大實驗前的安全操作。
- *效益*：快速完成逐題稽核與探索性統計，提前抓出僅看 `summary_*.csv` 平均值會忽略的隱藏 Token 差異與 API 卡頓離群值。
- **遇到的問題與限制**
1. **`avg_reasoning_tokens` 全數為空值**
    - **問題**：AI 初版腳本讀取 OpenAI 格式的 `completion_tokens_details.reasoning_tokens`，但 Gemini OpenAI 相容端點未填入該欄位（明細表 60/60 筆皆為空值），容易讓人誤以為模型未進行內部思考。
    - **解決**：不手動修改原始 CSV，改在分析腳本額外計算 `hidden_tokens = total_tokens - (prompt_tokens + completion_tokens)`。初步顯示三組觸發比例存在明顯落差（`free_text` 17/20、`json_reason_first` 3/20、`json_answer_first` 6/20；配對精確 McNemar $p = 0.0005$ 與 $p = 0.0034$），但此數值仍屬推論值，後續需抽樣以 Gemini 原生端點核對是否完全對應 `thoughtsTokenCount`。
2. **延遲平均值失真與小樣本檢定力不足**
    - **問題**：`json_reason_first` 平均延遲達 10.53 秒，檢查後發現被單題 API 卡頓離群值（`orig_idx=463`，僅 181 total tokens、0 隱藏 Token 卻耗時 70.36 秒）拉高，排除後均值降為 7.38 秒，中位數僅 6.01 秒。此外，$N=20$ 下 `free_text`（20/20）與 `json_answer_first`（17/20）的精確 McNemar 雙尾檢定 $p = 0.2500$，尚不足以宣告準確率顯著下降。
    - **解決**：後續表格一律同時呈報均值與中位數／四分位距，並決定不憑 20 題急下結論，直接續跑擴大樣本至 $N=100$。
3. **摘要表空值混淆與擴大續跑的覆蓋／鎖檔風險**
    - **問題**：在 Excel 檢視 `summary_*.csv` 時，`free_text` 的 `json_raw_rate` 與 `order_obeyed_rate` 空白易與 API 未回傳的欄位混淆；且輸出檔名未包含 `--limit`，直接跑 100 題會覆蓋更新 20 題的 CSV 與 `config_*.json`，若同時開啟 Excel 也會在 Windows 下引發寫入鎖檔錯誤（`PermissionError`）。
    - **解決**：釐清 `free_text` 相關空白為「不適用（N/A）」、論文表格將明確標記 `N/A`；開跑 100 題前關閉 Excel 並備份試跑檔案，再沿用既有 `raw_*.jsonl` 斷點續跑以免重複耗費 API 額度。
4. **錯誤機制的人工覆核**
    - **問題**：需確認 `json_answer_first` 掉分究竟來自解析失敗、單純計算失誤，還是先輸出錯答案後的硬湊推導。
    - **解決**：人工檢視全部 3 筆錯題（`orig_idx=588, 599, 945`）原始輸出，確認格式合規率與欄位服從率皆為 100%（`strict_acc == any_acc`），且 3 題全數落在 `hidden_tokens == 0` 並出現篡改中間算式圓謊的現象（如 `156 / 3 = 51`、`20 + 8 + 20 = 44`、`6 + 3 + 2 = 11`），確認值得作為論文 Case Study。

## 階段六：文獻 BibTeX 核對與 LaTeX 模板審校

- **AI 協助內容**
  - 逐篇將網站匯出的 BibTeX 條目（`kojima2023largelanguagemodelszeroshot`、`sclar2024quantifyinglanguagemodelssensitivity`）與本地原始 PDF（`2205.11916v4.pdf`、`2310.11324v2.pdf`）比對，確認標題、作者拼字與順序、arXiv ID、`primaryClass` 及連結皆無誤。
  - 審校課程官方 `template.tex` 與更新後的 `template (1).tex`，列出作者資訊、PDF metadata、套件設定（`amsmath`、`natbib`、`unsrtnat`）與待替換的佔位區塊（Abstract、Table 1–3、Figure 1、Conclusion 與 AI Usage Statement 時態）。
  - *效益*：快速抓出容易遺漏的細節（如 `unsrtnat` 轉小寫風險、`avg_reasoning_tokens` 空值欄位標記、`will be` 改為過去式等）。
- **遇到的問題與限制**
  - **預印本與正式會議格式差異**：AI 指出兩篇論文分別已發表於 NeurIPS 2022 與 ICLR 2024，建議改用 `@inproceedings`；另外 `unsrtnat` 樣式在編譯時可能將標題 `or: How I learned...` 轉為小寫，且部分 `.bst` 可能省略 `eprint` 等欄位。
  - **貼上格式與檔名混淆**：貼入多個 BibTeX 條目時夾帶了分隔用分號 `;`；此外確認 Overleaf 檔名與內文引用鍵名是否一致（如 `template.tex` 與 `template (1).tex`）。
- **人工處置與解決方式**
  - 人工評估課程要求後，決定**保留網站匯出的 `@misc` 格式**（確保連結正確與來源可稽核），不強制改寫為 `@inproceedings`，但提醒移除多餘的 `;` 並視需要加上 `{How} {I}` 大寫保護。
  - 確認 `template (1).tex` 中 5 篇文獻的 citation keys 皆已對應正確，補入作者聯絡信箱 `as2289553790408@gmail.com`，並將所有尚未完成的表格、圖表與結論佔位處保留標記，待擴大實驗完成後再一併替換。

## 階段七：跨模型擴展、論證深化與分析自動化

- **AI 協助內容**
  - 對照作業評分標準（`hw3.pptx`）與 4 篇新增文獻，評估實驗已足夠紮實，建議改以零 API 成本的「`json_answer_first` 錯題分類（呼應 Post-hoc Rationalisation）」及「Discussion 語意可靠性論證（呼應 JSON Is Not Enough）」加深論文厚度。
  - 產出跨模型自動化統計與繪圖腳本 `analyze_and_plot.py`（匯總 CSV、繪製 `fig_cross_model.pdf`、匯出錯題稽核檔 `error_audit_json_answer_first.csv`）及 Discussion 英文草稿。
  - 協助診斷 `gemini-3.8-flash` 中斷原因，並提供 Groq 與本機 Ollama 的 OpenAI 相容端點擴充程式碼（`--provider` 切換）。
  - 規劃 5 分鐘 YouTube 簡報影片的 7 頁極簡 PPT 架構（3 分鐘論文 + 2 分鐘 AI 使用反思）。
- **遇到的問題與限制**
  1. **`gemini-3.8-flash` 觸發 API 限流中斷**：跑至 `[16/60]` 時連續遭遇 `RateLimitError`（HTTP 429），5 次指數退避重試逾時中止。
  2. **API 平台名稱混淆**：初期誤將 Windows 環境變數中的 `GROQ_API_KEY`（`gsk_` 開頭）當成 xAI 的 Grok 金鑰。
  3. **Groq 模型名稱已更動（HTTP 404）**：AI 建議測試的 `llama-3.3-70b-versatile` 在目前帳號權限中回傳 `model_not_found`。
- **人工處置與解決方式**
  1. 確認 `gemini-3.8-flash` 前 15 筆（5 題 × 3 模式）已安全寫入 CSV 且全數答對，暫緩重試、優先轉往其他模型以免乾等限流。
  2. 核對環境變數截圖確認為 Groq 平台，免去重新申請 xAI 金鑰，改以內建 `http.client` 查詢 `/openai/v1/models` 取得可用清單，選定 `qwen/qwen3.8-27b` 作為跨廠商開源對照組。
  3. 同步在本機安裝 Ollama 並下載 `llama3.1:8b`，作為無隱藏思考（`hidden_tokens == 0`）、不受 API 限流影響的第三組本機對照模型。

## 階段八：本機 Ollama 除錯、大樣本實測與實驗矩陣定案

- **AI 協助內容**
- 擴充 `run_experiment.py` 支援 `--provider ollama`（本機端點 `http://localhost:11434/v1`）並將金鑰檢查改為依 provider 分流。
- 協助判讀 `ollama ps` 與 `nvidia-smi` 輸出，並分析 `llama3.1:8b` 無輸出卡死原因，建議加入 `max_tokens: 1024` 作為輸出截斷保護。
- 完成 `qwen/qwen3.8-27b`（$N=20$）與 `llama3.1:8b`（$N=20$、$N=100$）之配對精確 McNemar 檢定、截斷次數統計與 Token 效率比較。
- **遇到的問題與限制**
1. **本機 `llama3.1:8b` 卡住 10 分鐘無進度**：GPU 使用率達 98%、風扇全速運轉但終端機未印出 `[1/60]`，主因是初版腳本未設 `max_tokens`，小模型在 `temperature=0.0` 下陷入重複輸出迴圈並跑滿 4096 context。
2. **Groq API 免費額度限制**：`qwen/qwen3.8-27b` 擴大至 100 題仍需額外 240 次呼叫，受限於 Groq 免費層級每日上限（100 RPD），短時間內難以單靠免費額度在截止前補齊。
- **人工處置與解決方式**
1. 以 `Ctrl+C` 中斷並透過 `ollama stop llama3.1:8b` 卸載模型，在 `run_experiment.py` 補上 `"max_tokens": 1024`；先以 `--limit 1` 驗證發現 `free_text` 與 `json_answer_first` 確實雙雙撞滿 1024 tokens 截斷，而 `json_reason_first` 僅 129 tokens 即完成。
2. 順利完成 `llama3.1:8b` 的 $N=20$ 備份與 $N=100$ 完整實測，證實 `json_answer_first` 準確率崩盤至 12%（vs. `json_reason_first` 81%, $p = 3.39\times 10^{-21}$）且伴隨 43/100 題截斷。
3. 考量作業截止時間（12/20），決定不再等待 Groq 隔日額度，正式將實驗矩陣定案為「**3 模型跨架構比較（$N=20$）＋ 2 模型大樣本驗證（$N=100$）**」，轉入圖表繪製、論文填值與簡報錄影階段。

## 階段九：圖表優化、LaTeX 編譯除錯、人工數據核對與定稿

- **AI 協助內容**
  - 更新 `analyze_and_plot.py` 一次產出兩張同 $N$ 配對比較圖（`fig_cross_model_n20.pdf`、`fig_full_n100.pdf`）與錯誤稽核表（`error_audit_json_answer_first_n100.csv`），並針對圖表數值標籤壓線問題進行版面調整。
  - 補齊 `template.tex` 中 `Abstract`、`Method`、`Experiments`、`Discussion`、`Limitations`、`Conclusion` 與 `AI Usage Statement` 全文內容。
  - 逐頁審校編譯後的 `112502010_HW3_Report.pdf`，並產出中文版 `README.md` 與 GitHub 推送指令（含 `.gitignore` 阻擋 `.env` 提醒）。
- **遇到的問題與限制**
  1. **圖表排版與套件缺失**：初次執行 `analyze_and_plot.py` 缺少 `matplotlib`；產出初版圖表時，`589` 與 `645` 等數值標籤壓在虛線格線上，且 X 軸模型名稱傾斜略顯擁擠。
  2. **`csvsimple` 編譯報錯（`Missing $ inserted` / `Extra }`）**：嘗試在 Overleaf 用 `\csvreader` 動態讀取 `summary_*.csv` 時，因 `model` 欄位含換行字元、`condition` 欄位含底線 `_`，加上 `head to column names` 不相容含底線欄位名稱，導致連續編譯失敗。
  3. **轉寫靜態表格時的數據誤填與貼錯行**：改用標準 LaTeX `tabular` 後，人工覆核 PDF 時抓出 Table 2 中 `Gemini 3.5 Flash-Lite`（$N=100$）誤填了 $N=20$ 的舊 `Hidden Trigger (%)`（`85.0 / 15.0 / 30.0`）且 `Avg. Total Tok.` 被四捨五入為整數；第一次修正時又誤將該三行覆蓋到 Table 1 的 `Qwen 3.8 27B (Groq)` 位置。
  4. **細節文法與引用格式瑕疵**：Related Work 中單數主詞 `Li [8] emphasize` 動詞未加 s，且 `unsrtnat` 樣式會將參考文獻標題中的 `I`、`LLM`、`JSON` 強制轉為小寫。
- **人工處置與解決方式**
  1. 安裝 `matplotlib` 並更新 `requirements.txt`；在繪圖腳本加入 `zorder` 層級控制、Y 軸上限留白（`max_tok * 1.18`）與白底文字框 `bbox`，並將 X 軸標籤改為水平置中換行，產出無重疊的向量圖表。
  2. 放棄易踩坑的 `csvsimple` 動態讀取，改採穩定的標準 LaTeX `tabular` 填入原始數據，順利解決 Overleaf 編譯錯誤。
  3. 逐格比對 `summary_cross_model_n20.csv` 與 `summary_full_n100.csv`，將 Table 1 的 `Qwen 3.8 27B (Groq)` 完整復原（並將 Gemini `json_answer_first` 修正為 `289.8`），將 Table 2 的 Gemini $N=100$ 修正為 `490.5 / 286.6 / 345.5` 與 `90.0 / 17.0 / 21.0`，同時修正 `emphasizes` 文法。
  4. 確認最終 `112502010_HW3_Report.pdf` 共 7 頁數據、圖表與引用皆無誤，完成 `README.md` 與專案歸檔，準備推送至 GitHub 並進行簡報錄影。