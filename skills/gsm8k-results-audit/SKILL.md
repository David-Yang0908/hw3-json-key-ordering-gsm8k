---
name: gsm8k-results-audit
description: 稽核 GSM8K 實驗的嚴格準確率、平均總 Token 消耗、隱藏思考觸發率，以及 JSON answer-first 的截斷與圓謊失敗案例，確保論文表格與 CSV 原始紀錄完全一致。
---

# GSM8K 實驗結果與論文數據稽核技能

## 使用時機
在編譯或繳交最終 PDF 報告前觸發，用於逐項核對論文內所有數字宣稱是否與最新產出的 CSV 紀錄完全相符。

## 檢查輸入檔案
- `figures/summary_cross_model_n20.csv`
- `figures/summary_full_n100.csv`
- `figures/error_audit_json_answer_first_n100.csv`

## 稽核步驟與清單
1. **核對 Table 1 與 Figure 1（$N=20$ 三模型跨架構對照）**
   - 確認 Gemini 3.5 Flash-Lite、Qwen 3.8 27B (Groq)、Llama 3.1 8B (Ollama) 的 Strict Accuracy 與 Avg. Total Tokens 與 `summary_cross_model_n20.csv` 一致（特別確認 Gemini `json_answer_first` 為 `289.8` tokens）。
2. **核對 Table 2 與 Figure 2（$N=100$ 雙模型大樣本驗證）**
   - 確認 Gemini 3.5 Flash-Lite 的 Avg. Total Tokens（`490.5 / 286.6 / 345.5`）與 Hidden Trigger Rate（`90.0% / 17.0% / 21.0%`）未被誤填為 $N=20$ 的舊數值。
   - 確認 Llama 3.1 8B 的數值與 `summary_full_n100.csv` 完全一致。
3. **核對 Table 3（$N=100$ `json_answer_first` 錯誤稽核）**
   - 確認總錯題數為 114 題（Gemini 26 題、Llama 88 題）。
   - 確認 Llama 撞滿 `max_tokens=1024` 截斷數為 43/100（佔錯題 48.9%），且所有完整輸出皆 100% 服從欄位順序（`order_obeyed == True`）。
4. **回報格式**
   - 逐表列出「CSV 原始值 vs. 論文填入值」，標註任何不一致處與需修正的表格列。