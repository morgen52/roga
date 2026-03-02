import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
ARTIFACT_ROOT = SCRIPT_DIR.parent
DEFAULT_SHEETCOPILOT_FULL_DIR = ARTIFACT_ROOT / "benchmarks" / "SheetCopilot_full"
DEFAULT_DATASET_XLSX = DEFAULT_SHEETCOPILOT_FULL_DIR / "dataset.xlsx"
DEFAULT_TASK_SHEETS_DIR = DEFAULT_SHEETCOPILOT_FULL_DIR / "task_sheets"
DEFAULT_OUTPUT_ROOT = SCRIPT_DIR / "output" / "sheetcopilot_41"
DEFAULT_RESULTS_DIR = SCRIPT_DIR / "results" / "sheetcopilot_41"
MAIN_PY = SCRIPT_DIR / "main.py"


def normalize_text(value) -> str:
    if pd.isna(value):
        return ""
    return str(value)


def _get_cell(row, key: str, fallback_idx: int) -> str:
    if key in row.index:
        return normalize_text(row[key])
    return normalize_text(row.iloc[fallback_idx])


def _status_from_output(output: str) -> str:
    if "</DONE>FINISHED</DONE>" in output:
        return "finished"
    return "not_finished"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SheetCopilot benchmark with ROGA (camera-ready artifact).")
    parser.add_argument(
        "--dataset_xlsx",
        type=str,
        default=str(DEFAULT_DATASET_XLSX),
        help="Path to SheetCopilot dataset.xlsx (default: artifact/benchmarks/SheetCopilot_full/dataset.xlsx)",
    )
    parser.add_argument(
        "--task_sheets_dir",
        type=str,
        default=str(DEFAULT_TASK_SHEETS_DIR),
        help="Path to SheetCopilot task_sheets directory (default: artifact/benchmarks/SheetCopilot_full/task_sheets)",
    )
    parser.add_argument("--num_cases", type=int, default=0, help="If >0, run first N rows after start offset; else run to end_case/EOF.")
    parser.add_argument("--start_case", type=int, default=1, help="1-based inclusive case id in dataset order.")
    parser.add_argument("--end_case", type=int, default=0, help="1-based inclusive end case id; 0 means no explicit end.")
    parser.add_argument("--model_type", type=str, default="dev-gpt-41-longco-2025-04-14")
    parser.add_argument("--max_step", type=int, default=10)
    parser.add_argument("--timeout_sec", type=int, default=1200)
    parser.add_argument("--output_root", type=str, default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--results_dir", type=str, default=str(DEFAULT_RESULTS_DIR))
    parser.add_argument("--case_prefix", type=str, default="sheetcopilot")
    parser.add_argument("--reuse_existing", action="store_true", default=True)
    parser.add_argument("--sleep_sec", type=float, default=0.0)
    args = parser.parse_args()

    dataset_xlsx = Path(args.dataset_xlsx).resolve()
    task_sheets_dir = Path(args.task_sheets_dir).resolve()

    if not dataset_xlsx.exists():
        raise FileNotFoundError(
            "dataset.xlsx not found: "
            f"{dataset_xlsx}. "
            "Place full data under artifact/benchmarks/SheetCopilot_full or pass --dataset_xlsx explicitly."
        )
    if not task_sheets_dir.exists():
        raise FileNotFoundError(
            "task_sheets dir not found: "
            f"{task_sheets_dir}. "
            "Place full data under artifact/benchmarks/SheetCopilot_full or pass --task_sheets_dir explicitly."
        )

    output_root = Path(args.output_root).resolve()
    results_dir = Path(args.results_dir).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(dataset_xlsx, engine="openpyxl")
    total_rows = len(df)

    start_idx = max(1, args.start_case) - 1
    if start_idx >= total_rows:
        raise ValueError(f"start_case={args.start_case} exceeds dataset length={total_rows}")

    end_idx = total_rows - 1
    if args.end_case > 0:
        end_idx = min(end_idx, args.end_case - 1)
    if args.num_cases > 0:
        end_idx = min(end_idx, start_idx + args.num_cases - 1)

    if end_idx < start_idx:
        raise ValueError("No cases selected. Check start_case/end_case/num_cases.")

    selected = list(range(start_idx, end_idx + 1))

    done_cnt = 0
    timeout_cnt = 0
    skipped_cnt = 0

    for i in selected:
        row = df.iloc[i]
        task_id = i + 1

        file_name = _get_cell(row, "Sheet Name", 0)
        if not file_name.lower().endswith(".xlsx"):
            file_name += ".xlsx"
        context = _get_cell(row, "Context", 2)
        instruction = _get_cell(row, "Instructions", 3)

        src_file = task_sheets_dir / file_name
        result_path = results_dir / f"{task_id}_result.txt"

        case_name = f"{args.case_prefix}_{task_id}"
        case_dir = output_root / case_name
        case_dir.mkdir(parents=True, exist_ok=True)

        if (
            args.reuse_existing
            and result_path.exists()
            and "</DONE>FINISHED</DONE>" in result_path.read_text(encoding="utf-8", errors="ignore")
        ):
            print(f"[{task_id}] reuse existing result ({case_name})")
            done_cnt += 1
            continue

        if not src_file.exists():
            skipped_cnt += 1
            result_path.write_text(
                f"task_id: {task_id}\n"
                f"file: {file_name}\n"
                f"status: skipped\n"
                f"reason: source sheet not found: {src_file}\n",
                encoding="utf-8",
            )
            print(f"[{task_id}] skip: {src_file} not found")
            continue

        local_file = case_dir / file_name
        shutil.copy2(src_file, local_file)

        cmd = [
            sys.executable,
            str(MAIN_PY),
            "--file_path",
            str(local_file),
            "--instruction",
            instruction,
            "--context",
            context,
            "--output_dir",
            str(case_dir),
            "--model_type",
            args.model_type,
            "--max_step",
            str(args.max_step),
            "--no_color_print",
        ]

        print(f"[{task_id}] running {case_name} ({file_name})")
        started = time.time()
        status = "not_finished"
        output = ""

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(SCRIPT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=args.timeout_sec,
            )
            output = proc.stdout
            status = _status_from_output(output)
            if status == "finished":
                done_cnt += 1
        except subprocess.TimeoutExpired as e:
            timeout_cnt += 1
            status = "timeout"
            output = (e.stdout or "") + "\n[TimeoutExpired]"

        elapsed = time.time() - started
        result_path.write_text(
            "\n".join(
                [
                    f"task_id: {task_id}",
                    f"file: {file_name}",
                    f"case_name: {case_name}",
                    f"status: {status}",
                    f"elapsed_sec: {elapsed:.2f}",
                    f"model_type: {args.model_type}",
                    f"max_step: {args.max_step}",
                    f"instruction: {instruction}",
                    "result:",
                    output,
                ]
            ),
            encoding="utf-8",
        )

        if args.sleep_sec > 0:
            time.sleep(args.sleep_sec)

    total_selected = len(selected)
    summary = {
        "dataset_xlsx": str(dataset_xlsx),
        "task_sheets_dir": str(task_sheets_dir),
        "start_case": args.start_case,
        "end_case_effective": end_idx + 1,
        "num_selected": total_selected,
        "finished_cases": done_cnt,
        "timeout_cases": timeout_cnt,
        "skipped_cases": skipped_cnt,
        "finished_rate": round(done_cnt / total_selected, 4) if total_selected > 0 else 0.0,
        "results_dir": str(results_dir),
        "output_root": str(output_root),
        "case_prefix": args.case_prefix,
        "model_type": args.model_type,
        "max_step": args.max_step,
    }

    summary_path = results_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
