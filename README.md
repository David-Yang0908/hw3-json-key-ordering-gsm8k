# 自由文本 vs. 結構化 JSON 輸出：欄位順序對 GSM8K 數學推理的影響

本儲存庫包含 **HW3 Mini-Thesis**（國立中央大學 資訊工程學系）的實驗程式碼、原始日誌、分析與繪圖腳本、AI 使用紀錄及最終報告 PDF，探討純 Prompt 層級的 JSON 格式與欄位順序（`reasoning`-first vs. `answer`-first）對 LLM 在 `openai/gsm8k` 多步驟數學推理上的影響。

## 核心實驗發現

* **`json_reason_first` 準確率持平 `free_text`，同時顯著節省 Token**：在 $N=100$ 實驗中，總 Token 消耗於 **Gemini 3.5 Flash-Lite** 減少 **41.4%**（286.6 vs. 490.5 tokens/題），於 **Llama 3.1 8B** 減少 **24.8%**（234.9 vs. 312.4 tokens/題），且在 Llama 上達到 **0/100** 截斷率。
* **`json_answer_first` 在所有架構上皆造成顯著準確率衰退**：
  * **Gemini 3.5 Flash-Lite ($N=100$)**：96.0% $\rightarrow$ **74.0%**
  * **Qwen 3.8 27B via Groq ($N=20$)**：100.0% $\rightarrow$ **55.0%** ($p = 0.0039$)
  * **Llama 3.1 8B via Ollama ($N=100$)**：81.0% $\rightarrow$ **12.0%** ($p = 3.39 \times 10^{-21}$)，且高達 **43/100** 題因陷入重複圓謊迴圈（post-hoc rationalization loops）撞滿 `max_tokens=1024` 截斷上限。

## 專案目錄結構

```text
.
├── run_experiment.py              # 主實驗腳本（支援 Gemini / Groq / Ollama）
├── analyze_and_plot.py            # 產出彙總 CSV、錯誤稽核表與 PDF/PNG 圖表
├── requirements.txt               # Python 套件相依清單
├── ai_log.md                      # AI 輔助開發與除錯反思紀錄
├── 112502010_HW3_Report.pdf       # 最終定稿報告（PDF）
├── outputs/                       # 最終 N=100 實驗結果（Gemini 與 Llama）
├── outputs_pilot20/               # N=20 三模型試跑備份（Gemini、Qwen 與 Llama）
└── figures/                       # 自動產生的圖表與跨模型彙總 CSV
    ├── fig_cross_model_n20.pdf
    ├── fig_full_n100.pdf
    ├── summary_cross_model_n20.csv
    ├── summary_full_n100.csv
    └── error_audit_json_answer_first_n100.csv
```

## 環境建置

1. 建立並啟動 Python 3.11 虛擬環境：
   ```bash
   conda create -n hw3_llm python=3.11 -y
   conda activate hw3_llm
   pip install -r requirements.txt
   ```
2. 在本機專案根目錄建立 `.env` 並填入 API 金鑰（**請勿將 `.env` 提交至 Git**）：
   ```env
   GEMINI_API_KEY=your_gemini_api_key
   GROQ_API_KEY=your_groq_api_key
   ```
   *(若要重現本機 Ollama 實驗，請先安裝 [Ollama](https://ollama.com) 並執行 `ollama pull llama3.1:8b`。)*

## 實驗重現指令

### 1. 執行推論實驗
```bash
# Gemini 3.5 Flash-Lite (N=100, reasoning_effort=low)
python run_experiment.py --provider gemini --model gemini-3.5-flash-lite --reasoning-effort low --temperature 0.0 --seed 42 --limit 100 --no-seed

# Qwen 3.8 27B via Groq (N=20, non-reasoning)
python run_experiment.py --provider groq --model qwen/qwen3.8-27b --reasoning-effort omit --temperature 0.0 --seed 42 --limit 20

# Llama 3.1 8B via local Ollama (N=100, non-reasoning, max_tokens=1024)
python run_experiment.py --provider ollama --model llama3.1:8b --reasoning-effort omit --temperature 0.0 --seed 42 --limit 100 --sleep 0
```

### 2. 產生圖表與跨模型彙總表
```bash
python analyze_and_plot.py
```
執行後所有圖表與彙總檔案（`fig_cross_model_n20.pdf/.png`、`fig_full_n100.pdf/.png`、`summary_cross_model_n20.csv`、`summary_full_n100.csv`、`error_audit_json_answer_first_n100.csv`）皆會儲存於 `figures/` 資料夾。

## 可重現性與參考資料

本儲存庫保留所有實驗設定快照（`config_*.json`）、原始回應紀錄（`*.jsonl`）與彙總 CSV 供稽核與重現。完整研究方法、配對統計檢定與文獻引用請參閱 `112502010_HW3_Report.pdf`。