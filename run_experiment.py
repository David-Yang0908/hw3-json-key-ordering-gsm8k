import argparse
import json
import math
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from datasets import load_dataset
from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)

# 讀取專案目錄下的 .env
load_dotenv(override=True)

PROMPTS = {
    "free_text": (
        "Solve the following math problem step by step. "
        "At the very end, write 'ANSWER: <number>' on its own line with only the final numeric value.\n\n"
        "Question: {question}"
    ),
    "json_reason_first": (
        "Solve the following math problem and return ONLY a single valid JSON object "
        "(no markdown code fences, no extra text). "
        'Use this exact key order: {{"reasoning": "<step-by-step solution>", "answer": <final number>}}.\n\n'
        "Question: {question}"
    ),
    "json_answer_first": (
        "Solve the following math problem and return ONLY a single valid JSON object "
        "(no markdown code fences, no extra text). "
        'Use this exact key order: {{"answer": <final number>, "reasoning": "<step-by-step solution>"}}.\n\n'
        "Question: {question}"
    ),
}


def extract_gold(answer_text: str) -> float:
    raw = answer_text.split("####")[-1].strip().replace(",", "")
    return float(raw)


def to_number(val):
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if math.isfinite(f) else None
    if isinstance(val, str):
        cleaned = val.replace(",", "").replace("$", "").strip()
        matches = re.findall(r"-?\d+(?:\.\d+)?", cleaned)
        if matches:
            return float(matches[-1])
    return None


def try_parse_json(text: str):
    """回傳 (dict_or_none, raw_json_without_fence: bool)"""
    stripped = text.strip()
    try:
        obj = json.loads(stripped)
        if isinstance(obj, dict):
            return obj, True
    except json.JSONDecodeError:
        pass

    # 嘗試移除 markdown code fence
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            obj = json.loads(fenced.group(1))
            if isinstance(obj, dict):
                return obj, False
        except json.JSONDecodeError:
            pass

    # 嘗試擷取最外層 { ... }
    start, end = stripped.find("{"), stripped.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(stripped[start : end + 1])
            if isinstance(obj, dict):
                return obj, False
        except json.JSONDecodeError:
            pass

    return None, False


def parse_response(mode: str, raw_text: str) -> dict:
    text = (raw_text or "").strip()
    result = {
        "pred": None,
        "parse_source": "failed",
        "format_compliant": False,
        "json_raw_valid": None,
        "json_parsed": None,
        "has_required_keys": None,
        "actual_key_order": None,
        "order_obeyed": None,
    }

    if mode == "free_text":
        matches = re.findall(r"ANSWER\s*:\s*\$?\s*(-?[\d,]+(?:\.\d+)?)", text, re.IGNORECASE)
        if matches:
            result["pred"] = float(matches[-1].replace(",", ""))
            result["parse_source"] = "answer_tag"
            result["format_compliant"] = True
            return result
    else:
        data, raw_ok = try_parse_json(text)
        result["json_raw_valid"] = raw_ok
        result["json_parsed"] = data is not None
        if data is not None:
            keys = list(data.keys())
            result["actual_key_order"] = ",".join(keys)
            has_keys = ("reasoning" in data) and ("answer" in data)
            result["has_required_keys"] = has_keys

            expected = ["reasoning", "answer"] if mode == "json_reason_first" else ["answer", "reasoning"]
            present_expected = [k for k in keys if k in expected]
            result["order_obeyed"] = (present_expected == expected)

            num = to_number(data.get("answer"))
            if num is not None:
                result["pred"] = num
                result["parse_source"] = "json_raw" if raw_ok else "json_extracted"
                result["format_compliant"] = has_keys
                return result

    # Fallback：僅供分析「寬鬆準確率」，不計入 format_compliant
    fallback_nums = re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
    if fallback_nums:
        result["pred"] = float(fallback_nums[0] if mode == "json_answer_first" else fallback_nums[-1])
        result["parse_source"] = "regex_fallback"
    return result


def call_gemini_with_retry(
    client: OpenAI,
    model: str,
    prompt: str,
    temperature: float,
    seed: int,
    reasoning_effort: str,
    pass_seed: bool,
    max_retries: int = 5,
):
    kwargs = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": 1024,  # <-- 加上這行，防止本機模型無限輸出卡死
    }
    if pass_seed:
        kwargs["seed"] = seed
    if reasoning_effort and reasoning_effort.lower() != "omit":
        kwargs["reasoning_effort"] = reasoning_effort

    for attempt in range(max_retries):
        t0 = time.perf_counter()
        try:
            resp = client.chat.completions.create(**kwargs)
            latency = time.perf_counter() - t0
            return resp, latency
        except (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError) as e:
            wait_s = min(15 * (2 ** attempt), 120)
            print(f"  [Retry {attempt + 1}/{max_retries}] {type(e).__name__}: waiting {wait_s}s ...")
            time.sleep(wait_s)
        except APIError as e:
            if getattr(e, "status_code", None) in (429, 500, 502, 503, 504):
                wait_s = min(15 * (2 ** attempt), 120)
                print(f"  [Retry {attempt + 1}/{max_retries}] {type(e).__name__}: {e} | cause={e.__cause__!r} -> waiting {wait_s}s ...")
                time.sleep(wait_s)
            else:
                raise
    raise RuntimeError(f"Failed after {max_retries} retries.")


def extract_usage(resp) -> dict:
    usage = getattr(resp, "usage", None)
    if not usage:
        return {
            "prompt_tokens": None,
            "completion_tokens": None,
            "reasoning_tokens": None,
            "total_tokens": None,
        }
    details = getattr(usage, "completion_tokens_details", None)
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
        "reasoning_tokens": getattr(details, "reasoning_tokens", None) if details else None,
        "total_tokens": getattr(usage, "total_tokens", None),
    }


def summarize_results(jsonl_path: Path, csv_path: Path, summary_path: Path, modes: list):
    if not jsonl_path.exists():
        print(f"No data file found at {jsonl_path}")
        return

    rows = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        print("Data file is empty.")
        return

    df = pd.DataFrame(rows).drop_duplicates(subset=["orig_idx", "mode"], keep="last")
    df = df.sort_values(["orig_idx", "mode"]).reset_index(drop=True)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    summary_rows = []
    for mode in modes:
        sub = df[df["mode"] == mode]
        if sub.empty:
            continue
        n = len(sub)
        strict_correct = int(sub["is_correct_strict"].sum())
        any_correct = int(sub["is_correct_any"].sum())
        fmt_ok = int(sub["format_compliant"].sum())
        avg_prompt = sub["prompt_tokens"].dropna().mean()
        avg_comp = sub["completion_tokens"].dropna().mean()
        avg_reason = sub["reasoning_tokens"].dropna().mean() if sub["reasoning_tokens"].notna().any() else None
        avg_total = sub["total_tokens"].dropna().mean()
        avg_lat = sub["latency_s"].dropna().mean()
        sum_total_tok = sub["total_tokens"].dropna().sum()
        tok_per_correct = (sum_total_tok / strict_correct) if strict_correct > 0 else None

        json_raw_rate = sub["json_raw_valid"].dropna().mean() if mode != "free_text" and sub["json_raw_valid"].notna().any() else None
        order_obeyed_rate = sub["order_obeyed"].dropna().mean() if mode != "free_text" and sub["order_obeyed"].notna().any() else None

        summary_rows.append({
            "mode": mode,
            "n": n,
            "strict_acc": round(strict_correct / n, 4),
            "any_acc": round(any_correct / n, 4),
            "format_compliance": round(fmt_ok / n, 4),
            "json_raw_rate": round(float(json_raw_rate), 4) if json_raw_rate is not None else None,
            "order_obeyed_rate": round(float(order_obeyed_rate), 4) if order_obeyed_rate is not None else None,
            "avg_prompt_tokens": round(float(avg_prompt), 1) if pd.notna(avg_prompt) else None,
            "avg_completion_tokens": round(float(avg_comp), 1) if pd.notna(avg_comp) else None,
            "avg_reasoning_tokens": round(float(avg_reason), 1) if avg_reason is not None and pd.notna(avg_reason) else None,
            "avg_total_tokens": round(float(avg_total), 1) if pd.notna(avg_total) else None,
            "tokens_per_correct": round(float(tok_per_correct), 1) if tok_per_correct is not None else None,
            "avg_latency_s": round(float(avg_lat), 2) if pd.notna(avg_lat) else None,
        })

    sum_df = pd.DataFrame(summary_rows)
    sum_df.to_csv(summary_path, index=False, encoding="utf-8-sig")

    print("\n=== Summary ===")
    print(sum_df.to_string(index=False))
    print(f"\nSaved detailed CSV : {csv_path}")
    print(f"Saved summary CSV  : {summary_path}")


def main():
    parser = argparse.ArgumentParser(description="GSM8K format & JSON key-order experiment using Gemini API.")
    parser.add_argument("--model", default="gemini-4-hydrogen", help="Gemini model ID.")
    parser.add_argument("--provider", default="gemini", choices=["gemini", "groq", "ollama"], help="API provider.")
    parser.add_argument("--limit", type=int, default=20, help="Number of GSM8K test problems (use 20 for pilot, 100-200 for full).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for sampling & API.")
    parser.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature.")
    parser.add_argument("--reasoning-effort", default="low", help="minimal/low/medium/high, or 'omit' to exclude the parameter.")
    parser.add_argument("--no-seed", action="store_true", help="Do not pass seed to API if the endpoint rejects it.")
    parser.add_argument("--modes", default="free_text,json_reason_first,json_answer_first", help="Comma-separated modes.")
    parser.add_argument("--sleep", type=float, default=6.5, help="Seconds to pause between API calls (safe for ~10 RPM).")
    parser.add_argument("--output-dir", default="outputs", help="Directory to store results.")
    parser.add_argument("--summarize-only", action="store_true", help="Only rebuild CSVs from existing JSONL without calling API.")
    args = parser.parse_args()

    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    for m in modes:
        if m not in PROMPTS:
            sys.exit(f"Unknown mode: {m}. Valid modes: {list(PROMPTS.keys())}")

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_model = re.sub(r"[^a-zA-Z0-9._-]+", "_", args.model)
    tag = f"{safe_model}__eff-{args.reasoning_effort}__t-{args.temperature}__s-{args.seed}"
    jsonl_path = out_dir / f"raw_{tag}.jsonl"
    csv_path = out_dir / f"results_{tag}.csv"
    summary_path = out_dir / f"summary_{tag}.csv"
    config_path = out_dir / f"config_{tag}.json"

    if args.summarize_only:
        summarize_results(jsonl_path, csv_path, summary_path, modes)
        return

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        sys.exit("GEMINI_API_KEY not found. Put GEMINI_API_KEY=your_key in .env or set it in your terminal.")

    if args.provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            sys.exit("GROQ_API_KEY not found in environment or .env.")
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )
    elif args.provider == "ollama":
        client = OpenAI(
            api_key="ollama",  # Ollama 不驗證 key，但 OpenAI SDK 要求必填
            base_url="http://localhost:11434/v1",
        )
    else:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            sys.exit("GEMINI_API_KEY not found. Put GEMINI_API_KEY=your_key in .env or set it in your terminal.")
        client = OpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )

    # 紀錄實驗設定以利論文重現
    config = {
        "model": args.model,
        "dataset": "openai/gsm8k (main, test)",
        "limit": args.limit,
        "seed": args.seed,
        "temperature": args.temperature,
        "reasoning_effort": args.reasoning_effort,
        "pass_seed": not args.no_seed,
        "modes": modes,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")

    # 載入並固定順序抽樣（保證 limit=20 是 limit=100 的前綴，可直接續跑）
    ds = load_dataset("openai/gsm8k", "main", split="test")
    items = [(i, row["question"], row["answer"]) for i, row in enumerate(ds)]
    random.Random(args.seed).shuffle(items)
    selected = items[: args.limit]

    # 載入已完成的 (orig_idx, mode) 以支援斷點續跑
    done_keys = set()
    if jsonl_path.exists():
        with jsonl_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    done_keys.add((rec["orig_idx"], rec["mode"]))

    total_tasks = len(selected) * len(modes)
    todo_tasks = [(orig_idx, q, a, mode) for orig_idx, q, a in selected for mode in modes if (orig_idx, mode) not in done_keys]
    print(f"Model: {args.model} | Effort: {args.reasoning_effort} | Total: {total_tasks} | Done: {total_tasks - len(todo_tasks)} | Remaining: {len(todo_tasks)}")

    with jsonl_path.open("a", encoding="utf-8") as fout:
        for step, (orig_idx, question, gold_str, mode) in enumerate(todo_tasks, start=1):
            gold = extract_gold(gold_str)
            prompt = PROMPTS[mode].format(question=question)
            resp, latency = call_gemini_with_retry(
                client=client,
                model=args.model,
                prompt=prompt,
                temperature=args.temperature,
                seed=args.seed,
                reasoning_effort=args.reasoning_effort,
                pass_seed=not args.no_seed,
            )
            raw_text = (resp.choices[0].message.content or "") if resp.choices else ""
            parsed = parse_response(mode, raw_text)
            usage = extract_usage(resp)

            pred = parsed["pred"]
            is_correct_any = (pred is not None) and (abs(pred - gold) < 1e-6)
            is_correct_strict = bool(parsed["format_compliant"] and is_correct_any)

            record = {
                "orig_idx": orig_idx,
                "mode": mode,
                "gold": gold,
                "pred": pred,
                "is_correct_strict": is_correct_strict,
                "is_correct_any": is_correct_any,
                "format_compliant": parsed["format_compliant"],
                "parse_source": parsed["parse_source"],
                "json_raw_valid": parsed["json_raw_valid"],
                "json_parsed": parsed["json_parsed"],
                "has_required_keys": parsed["has_required_keys"],
                "actual_key_order": parsed["actual_key_order"],
                "order_obeyed": parsed["order_obeyed"],
                "prompt_tokens": usage["prompt_tokens"],
                "completion_tokens": usage["completion_tokens"],
                "reasoning_tokens": usage["reasoning_tokens"],
                "total_tokens": usage["total_tokens"],
                "latency_s": round(latency, 3),
                "raw_response": raw_text,
            }
            fout.write(json.dumps(record, ensure_ascii=False) + "\n")
            fout.flush()

            status = "OK" if is_correct_strict else ("ANY" if is_correct_any else "X")
            print(f"[{step}/{len(todo_tasks)}] idx={orig_idx:<4} mode={mode:<18} gold={gold:<6} pred={str(pred):<8} fmt={str(parsed['format_compliant']):<5} {status}")

            if step < len(todo_tasks) and args.sleep > 0:
                time.sleep(args.sleep)

    summarize_results(jsonl_path, csv_path, summary_path, modes)


if __name__ == "__main__":
    main()