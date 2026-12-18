from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# 建立輸出資料夾
FIG_DIR = Path("figures")
FIG_DIR.mkdir(parents=True, exist_ok=True)

COND_ORDER = ["free_text", "json_reason_first", "json_answer_first"]
COLORS = {
    "free_text": "#4C72B0",
    "json_reason_first": "#55A868",
    "json_answer_first": "#C44E52",
}
LABELS = {
    "free_text": "Free Text",
    "json_reason_first": "JSON (Reason First)",
    "json_answer_first": "JSON (Answer First)",
}


def load_and_prepare(file_map: dict[str, Path]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """讀取指定模型清單的 CSV，並回傳 (明細 DataFrame, 彙總 DataFrame)。"""
    dfs = []
    for display_name, csv_path in file_map.items():
        if not csv_path.exists():
            print(f"[警告] 找不到檔案，已略過：{csv_path}")
            continue
        df = pd.read_csv(csv_path)
        df["model"] = display_name

        # 相容不同欄位命名
        if "mode" in df.columns and "condition" not in df.columns:
            df["condition"] = df["mode"]
        if "is_correct_strict" in df.columns and "correct" not in df.columns:
            df["correct"] = df["is_correct_strict"].astype(int)
        else:
            df["correct"] = df["correct"].astype(int)

        if "hidden_tokens" not in df.columns:
            if {"total_tokens", "prompt_tokens", "completion_tokens"}.issubset(df.columns):
                df["hidden_tokens"] = (
                    df["total_tokens"] - (df["prompt_tokens"] + df["completion_tokens"])
                ).clip(lower=0)
            else:
                df["hidden_tokens"] = 0

        dfs.append(df)

    if not dfs:
        raise FileNotFoundError("沒有成功讀取任何 CSV 檔案，請確認路徑。")

    all_df = pd.concat(dfs, ignore_index=True)

    summary = (
        all_df.groupby(["model", "condition"], dropna=False)
        .agg(
            n=("correct", "count"),
            accuracy=("correct", "mean"),
            avg_total_tokens=("total_tokens", "mean"),
            avg_completion_tokens=("completion_tokens", "mean"),
            avg_hidden_tokens=("hidden_tokens", "mean"),
            hidden_trigger_rate=("hidden_tokens", lambda s: (s > 0).mean()),
        )
        .reset_index()
    )
    summary["accuracy_pct"] = (summary["accuracy"] * 100).round(1)
    summary["avg_total_tokens"] = summary["avg_total_tokens"].round(1)
    summary["hidden_trigger_pct"] = (summary["hidden_trigger_rate"] * 100).round(1)
    return all_df, summary


def plot_comparison(summary: pd.DataFrame, model_order: list[str], title_suffix: str, out_stem: str):
    """繪製雙欄比較圖（左：Strict Accuracy，右：Average Total Tokens）。"""
    models = [m for m in model_order if m in summary["model"].unique()]
    x = np.arange(len(models))
    width = 0.25

    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.9), constrained_layout=True)

    # 先畫底層格線（zorder=0）
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)

    # 計算右圖 Y 軸上限，留足頂部空間避免數字卡到外框或格線
    max_tok = summary["avg_total_tokens"].max()
    tok_ylim = max_tok * 1.18 if pd.notna(max_tok) and max_tok > 0 else 100

    # 數值標籤白底，防止壓在虛線上難讀
    label_bbox = dict(boxstyle="square,pad=0.12", facecolor="white", edgecolor="none", alpha=0.85)

    for i, cond in enumerate(COND_ORDER):
        sub = summary[summary["condition"] == cond].set_index("model").reindex(models)
        acc_vals = sub["accuracy_pct"].fillna(0)
        tok_vals = sub["avg_total_tokens"].fillna(0)

        bars0 = axes[0].bar(
            x + (i - 1) * width, acc_vals, width, label=LABELS[cond], color=COLORS[cond], zorder=3
        )
        bars1 = axes[1].bar(
            x + (i - 1) * width, tok_vals, width, label=LABELS[cond], color=COLORS[cond], zorder=3
        )

        # 標註數值（動態間距 + 置於最上層）
        for b in bars0:
            h = b.get_height()
            axes[0].text(
                b.get_x() + b.get_width() / 2,
                h + 2.0,
                f"{h:.0f}%",
                ha="center",
                va="bottom",
                fontsize=7.8,
                zorder=5,
                bbox=label_bbox,
            )
        for b in bars1:
            h = b.get_height()
            axes[1].text(
                b.get_x() + b.get_width() / 2,
                h + tok_ylim * 0.018,
                f"{h:.0f}",
                ha="center",
                va="bottom",
                fontsize=7.8,
                zorder=5,
                bbox=label_bbox,
            )

    axes[0].set_title(f"Strict Accuracy ({title_suffix})", fontsize=11, pad=8)
    axes[0].set_ylabel("Accuracy (%)")
    axes[0].set_ylim(0, 118)
    axes[0].set_yticks([0, 20, 40, 60, 80, 100])
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(models, rotation=0, ha="center", fontsize=9)

    axes[1].set_title(f"Average Total Tokens ({title_suffix})", fontsize=11, pad=8)
    axes[1].set_ylabel("Tokens / Question")
    axes[1].set_ylim(0, tok_ylim)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(models, rotation=0, ha="center", fontsize=9)

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles, leg_labels, loc="upper center", bbox_to_anchor=(0.5, 1.09), ncol=3, frameon=False, fontsize=9.5
    )

    pdf_path = FIG_DIR / f"{out_stem}.pdf"
    png_path = FIG_DIR / f"{out_stem}.png"
    plt.savefig(pdf_path, bbox_inches="tight")
    plt.savefig(png_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {pdf_path} & {png_path}")


def main():
    # ==========================================================
    # 圖 1：3 模型跨架構橫向對照（N=20，完全同題號配對）
    # ==========================================================
    n20_files = {
        "Gemini 3.5\nFlash-Lite": Path("outputs_pilot20/results_gemini-3.5-flash-lite__eff-low__t-0.0__s-42.csv"),
        "Qwen 3.8 27B\n(Groq)": Path("outputs_pilot20/results_qwen_qwen3.8-27b__eff-omit__t-0.0__s-42.csv"),
        "Llama 3.1 8B\n(Ollama)": Path("outputs_pilot20/results_llama3.1_8b__eff-omit__t-0.0__s-42.csv"),
    }
    n20_order = list(n20_files.keys())

    df_n20, sum_n20 = load_and_prepare(n20_files)
    sum_n20.to_csv(FIG_DIR / "summary_cross_model_n20.csv", index=False)
    print("\n=== [N=20] Cross-Model Summary ===")
    print(sum_n20[["model", "condition", "n", "accuracy_pct", "avg_total_tokens", "hidden_trigger_pct"]].to_string(index=False))
    plot_comparison(sum_n20, n20_order, "N=20", "fig_cross_model_n20")

    # ==========================================================
    # 圖 2：2 模型大樣本深度驗證（N=100，完全同題號配對）
    # ==========================================================
    n100_files = {
        "Gemini 3.5\nFlash-Lite": Path("outputs/results_gemini-3.5-flash-lite__eff-low__t-0.0__s-42.csv"),
        "Llama 3.1 8B\n(Ollama)": Path("outputs/results_llama3.1_8b__eff-omit__t-0.0__s-42.csv"),
    }
    n100_order = list(n100_files.keys())

    df_n100, sum_n100 = load_and_prepare(n100_files)
    sum_n100.to_csv(FIG_DIR / "summary_full_n100.csv", index=False)
    print("\n=== [N=100] Full-Sample Summary ===")
    print(sum_n100[["model", "condition", "n", "accuracy_pct", "avg_total_tokens", "hidden_trigger_pct"]].to_string(index=False))
    plot_comparison(sum_n100, n100_order, "N=100", "fig_full_n100")

    # 匯出 N=100 的 json_answer_first 錯題，供論文錯誤稽核
    err_df = df_n100[(df_n100["condition"] == "json_answer_first") & (df_n100["correct"] == 0)].copy()
    err_df["error_category"] = ""  # 可填: post_hoc_rationalisation / arithmetic / misread / truncation / other
    err_df["notes"] = ""
    err_path = FIG_DIR / "error_audit_json_answer_first_n100.csv"
    err_df.to_csv(err_path, index=False, encoding="utf-8-sig")
    print(f"\nExported {len(err_df)} N=100 errors to {err_path}")


if __name__ == "__main__":
    main()