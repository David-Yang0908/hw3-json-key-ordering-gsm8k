# AI 使用反思（AI Usage Reflection）— HW3 Mini-Thesis

- **研究主題**：自由文本 vs. 結構化 JSON 輸出：欄位順序對 GSM8K 數學推理的影響
- **作者**：楊大正（學號：112502010）
- **主要使用工具**：Gemini（對話式 AI 輔助）
- **完整時間軸紀錄**：9 個開發階段的詳細除錯與對話紀錄請參閱 [`ai_log.md`](ai_log.md)。

---

## 1. 我如何使用 AI

在本專案中，我將 Gemini 定位為**工程與寫作協作工具**，而所有的實驗執行、除錯決策與事實核對皆由人工掌握：

* **研究收斂與實驗設計**：將作業方向收斂為可驗證的純 Prompt 假設（在 `openai/gsm8k` 固定抽樣 `seed=42` 下比較 `free_text`、`json_reason_first` 與 `json_answer_first`）。
* **程式碼骨架搭建**：產出 `run_experiment.py`（重試退避機制、JSONL 斷點續跑、JSON／Regex 解析器）與 `analyze_and_plot.py`（跨模型數據彙總、Matplotlib 繪圖、錯誤稽核表匯出）。
* **論文撰寫與排版**：將課程指定的單欄 `arxiv.sty` 模板改寫為最終 LaTeX 架構，潤飾學術語句，並協助產出 `README.md` 與簡報大綱。
* **Agent Skills 封裝（Bonus）**：將圖表與彙總表重生（`paper-figure-regen`）及論文數據稽核清單（`gsm8k-results-audit`）封裝為 `skills/` 目錄下可重複呼叫的 `SKILL.md` 技能檔。

---

## 2. AI 幫助最大的地方

1. **快速完成端到端原型開發**：自動搭建 `run_experiment.py` 與 `analyze_and_plot.py` 省去大量樣板程式碼時間，特別是 Markdown 圍欄清除、速率限制重試，以及橫跨 Gemini、Groq 與本機 Ollama 的 `--provider` 切換機制。
2. **加速探索性統計分析**：快速計算雙尾精確 McNemar 檢定、透過差值推導隱藏思考 Token（`total - (prompt + completion)`），並協助抓出單題 API 延遲離群值（例如 `orig_idx=463` 耗時 70.36 秒）。
3. **結構化論文草擬**：協助將實驗發現、研究限制與文獻脈絡（例如 Post-hoc rationalization 與 JSON 語意可靠性）組織成正式的單欄 LaTeX 論文內容。

---

## 3. AI 出錯與不足之處（以及我的人工修正）

雖然 AI 加速了前期開發，但在實作與收尾過程中仍出現了數個具體失誤，必須仰賴人工除錯與逐格稽核：

| 問題類別 | AI 出現的失誤／限制 | 人工驗證與修正方式 |
| :--- | :--- | :--- |
| **環境與 API 假設錯誤** | 建議使用未安裝的 `httpx` 除錯；`load_dotenv()` 未加 `override=True`，漏掉 Windows 殘留的舊 39 碼 `GEMINI_API_KEY`；預設將不支援的 `seed` 參數傳給 Gemini 相容端點。 | 改用 Python 內建 `http.client` 診斷；加上 `load_dotenv(override=True)`；新增 `--no-seed` 旗標並在 `config_*.json` 透明記錄 `pass_seed: false`。 |
| **平台與模型名稱混淆** | 初期誤將 `GROQ_API_KEY`（`gsk_` 開頭）當成 xAI Grok 金鑰；建議的 `llama-3.3-70b-versatile` 回傳 HTTP 404。 | 直接呼叫 `/openai/v1/models` 查詢 Groq 可用清單，改選 `qwen/qwen3.8-27b` 作為跨廠商對照模型。 |
| **本機 Ollama 無限迴圈** | 初版腳本未設 `max_tokens`，導致 `llama3.1:8b` 因重複圓謊迴圈撞滿 4,096 context，GPU 滿載 98% 卡死 10 分鐘。 | 透過 `ollama ps` 與 `nvidia-smi` 確診後補上 `max_tokens=1024`，並將 43/100 截斷率轉化為論文的重要實證發現。 |
| **LaTeX 編譯與表格數據誤填** | `csvsimple` 讀取含換行與底線的 CSV 報錯。改回靜態 `tabular` 時，AI 誤將 Table 2（Gemini $N=100$）填成舊的 $N=20$ 數值（`85.0 / 15.0 / 30.0`），且初次修正時又誤蓋掉 Table 1 的 Qwen 列。 | 逐格對照 `summary_cross_model_n20.csv` 與 `summary_full_n100.csv`，復原 Qwen 數據、修正 Gemini $N=100$（`490.5 / 286.6 / 345.5` 與 `90.0 / 17.0 / 21.0`），並修正文法（`Li [8] emphasizes`）。 |

---

## 4. 核心反思

AI 最適合用來**加速架構搭建、腳本撰寫與初稿整理**，但不能被當成未經查證的事實來源。這份專案最關鍵的防線，在於保留具確定性的 CSV／JSONL 原始紀錄與 `seed=42` 設定快照，並在定稿前逐格人工稽核每一個數字與 API 異常——這也正是我最後決定將 `gsm8k-results-audit` 封裝成可重複使用 Agent Skill 的原因。