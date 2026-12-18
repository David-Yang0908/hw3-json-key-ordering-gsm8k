---
name: paper-figure-regen
description: 從實驗原始輸出（outputs/ 與 outputs_pilot20/）重新產生 GSM8K JSON 欄位順序研究的跨模型比較圖表（N=20 與 N=100）及彙總 CSV 表格。
---

# 論文圖表與彙總表重生技能

## 使用時機
當 `outputs/` 或 `outputs_pilot20/` 中的實驗 CSV 更新，或需要重新產出論文內的向量圖表（Figure 1、Figure 2）與跨模型統計摘要表（Table 1、Table 2、Table 3）時觸發。

## 執行指令（於專案根目錄執行）
```bash
python analyze_and_plot.py
```

## 預期輸入
- `outputs/`：Gemini 3.5 Flash-Lite 與 Llama 3.1 8B 的 $N=100$ 完整實驗結果 CSV
- `outputs_pilot20/`：Gemini 3.5 Flash-Lite、Qwen 3.8 27B (Groq) 與 Llama 3.1 8B 的 $N=20$ 試跑結果 CSV

## 輸出檔案（儲存於 `figures/`）
- `figures/fig_cross_model_n20.pdf` 與 `.png`（三模型 $N=20$ 跨架構比較圖）
- `figures/fig_full_n100.pdf` 與 `.png`（雙模型 $N=100$ 大樣本驗證圖）
- `figures/summary_cross_model_n20.csv`
- `figures/summary_full_n100.csv`
- `figures/error_audit_json_answer_first_n100.csv`