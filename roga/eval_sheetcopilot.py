import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import yaml

COMPARE_AVAILABLE = True
COMPARE_IMPORT_ERROR = ""
try:
    from utils.compare_sheets import compare_workbooks, compare_workbooks_loose
except Exception as e:  # pragma: no cover
    COMPARE_AVAILABLE = False
    COMPARE_IMPORT_ERROR = str(e)


SCRIPT_DIR = Path(__file__).resolve().parent
ARTIFACT_ROOT = SCRIPT_DIR.parent
DEFAULT_SHEETCOPILOT_FULL_DIR = ARTIFACT_ROOT / "benchmarks" / "SheetCopilot_full"
DEFAULT_DATASET_XLSX = DEFAULT_SHEETCOPILOT_FULL_DIR / "dataset.xlsx"
DEFAULT_GT_ROOT = DEFAULT_SHEETCOPILOT_FULL_DIR / "task_sheet_answers_v2"
DEFAULT_OUTPUT_ROOT = SCRIPT_DIR / "output" / "sheetcopilot_41"
DEFAULT_RESULTS_DIR = SCRIPT_DIR / "results" / "sheetcopilot_41"
DEFAULT_EVAL_OUT = SCRIPT_DIR / "eval_results" / "sheetcopilot_41"


def _selected_case_ids(total_rows: int, start_case: int, end_case: int) -> List[int]:
    start_idx = max(1, start_case) - 1
    if start_idx >= total_rows:
        return []
    end_idx = total_rows - 1 if end_case <= 0 else min(total_rows - 1, end_case - 1)
    if end_idx < start_idx:
        return []
    return [i + 1 for i in range(start_idx, end_idx + 1)]


def _result_finished(result_file: Path) -> bool:
    if not result_file.exists():
        return False
    text = result_file.read_text(encoding="utf-8", errors="ignore")
    if "</DONE>FINISHED</DONE>" in text:
        return True
    for line in text.splitlines():
        if line.lower().startswith("status:"):
            return line.split(":", 1)[1].strip().lower() == "finished"
    return False


def _find_output_file(output_root: Path, case_name: str) -> Path:
    return output_root / case_name / "new_object.xlsx"


def _compare_with_any_gt(
    pred_file: Path,
    gt_dir: Path,
    loose: bool,
) -> Tuple[bool, str, Dict]:
    if not gt_dir.exists():
        return False, "", {"error": f"gt dir missing: {gt_dir}"}

    gt_files = [x for x in gt_dir.iterdir() if x.is_file() and x.suffix.lower() == ".xlsx" and "$" not in x.name]
    gt_files = sorted(gt_files, key=lambda p: p.name)

    if not gt_files:
        return False, "", {"error": f"no gt xlsx in: {gt_dir}"}

    last_report = {}
    for gt_file in gt_files:
        check_yaml = gt_file.with_name(gt_file.stem + "_check.yaml")
        if not check_yaml.exists():
            last_report = {"error": f"missing check board: {check_yaml}"}
            continue

        with check_yaml.open("r", encoding="utf-8") as f:
            board = yaml.load(f, Loader=yaml.Loader)

        if loose:
            report, ok = compare_workbooks_loose(str(gt_file), str(pred_file), board["check_board"])
        else:
            report, ok = compare_workbooks(str(gt_file), str(pred_file), board["check_board"])

        if ok:
            return True, gt_file.name, report

        last_report = report

    return False, "", last_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate ROGA SheetCopilot outputs.")
    parser.add_argument(
        "--dataset_xlsx",
        type=str,
        default=str(DEFAULT_DATASET_XLSX),
        help="Path to dataset.xlsx (default: artifact/benchmarks/SheetCopilot_full/dataset.xlsx)",
    )
    parser.add_argument(
        "--gt_root",
        type=str,
        default=str(DEFAULT_GT_ROOT),
        help="Path to task_sheet_answers_v2 (default: artifact/benchmarks/SheetCopilot_full/task_sheet_answers_v2)",
    )
    parser.add_argument("--output_root", type=str, default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--results_dir", type=str, default=str(DEFAULT_RESULTS_DIR))
    parser.add_argument("--case_prefix", type=str, default="sheetcopilot")
    parser.add_argument("--start_case", type=int, default=1)
    parser.add_argument("--end_case", type=int, default=0)
    parser.add_argument("--loose", action="store_true", default=False)
    parser.add_argument("--eval_out", type=str, default=str(DEFAULT_EVAL_OUT))
    args = parser.parse_args()

    dataset_xlsx = Path(args.dataset_xlsx).resolve()
    gt_root = Path(args.gt_root).resolve()
    output_root = Path(args.output_root).resolve()
    results_dir = Path(args.results_dir).resolve()
    eval_out = Path(args.eval_out).resolve()
    eval_out.mkdir(parents=True, exist_ok=True)

    if not dataset_xlsx.exists():
        raise FileNotFoundError(
            "dataset_xlsx not found: "
            f"{dataset_xlsx}. "
            "Place full data under artifact/benchmarks/SheetCopilot_full or pass --dataset_xlsx explicitly."
        )
    if not gt_root.exists():
        raise FileNotFoundError(
            "gt_root not found: "
            f"{gt_root}. "
            "Place full data under artifact/benchmarks/SheetCopilot_full or pass --gt_root explicitly."
        )

    df = pd.read_excel(dataset_xlsx, engine="openpyxl")
    case_ids = _selected_case_ids(len(df), args.start_case, args.end_case)
    if not case_ids:
        raise ValueError("No case selected. Check start_case/end_case.")

    checked: List[str] = []
    exec_success: List[str] = []
    output_success: List[str] = []
    pass_success: List[str] = []
    missing_gt: List[str] = []
    missing_pred: List[str] = []

    for task_id in case_ids:
        row = df.iloc[task_id - 1]
        case_name = f"{args.case_prefix}_{task_id}"
        checked.append(case_name)

        result_file = results_dir / f"{task_id}_result.txt"
        if _result_finished(result_file):
            exec_success.append(case_name)

        pred_file = _find_output_file(output_root, case_name)
        if not pred_file.exists():
            missing_pred.append(case_name)
            continue

        output_success.append(case_name)

        if not COMPARE_AVAILABLE:
            continue

        sheet_name = str(row["Sheet Name"]) if "Sheet Name" in row.index else str(row.iloc[0])
        sheet_dir_name = Path(sheet_name).stem
        task_no = int(row["No."]) if "No." in row.index else int(row.iloc[1])
        gt_dir = gt_root / sheet_dir_name / f"{task_no}_{sheet_dir_name}"

        ok, matched_gt, report = _compare_with_any_gt(pred_file, gt_dir, loose=args.loose)

        report_path = eval_out / f"{case_name}.json"
        report_payload = {
            "case_name": case_name,
            "task_id": task_id,
            "matched_gt": matched_gt,
            "pass": ok,
            "report": report,
        }
        report_path.write_text(json.dumps(report_payload, indent=2, ensure_ascii=False), encoding="utf-8")

        if not gt_dir.exists():
            missing_gt.append(case_name)

        if ok:
            pass_success.append(case_name)

    total = len(checked)

    pass_at_1: Optional[float]
    if COMPARE_AVAILABLE:
        pass_at_1 = round(len(pass_success) / total, 4)
    else:
        pass_at_1 = None

    summary = {
        "total": total,
        "exec_success_count": len(exec_success),
        "exec_at_1": round(len(exec_success) / total, 4),
        "output_success_count": len(output_success),
        "output_rate": round(len(output_success) / total, 4),
        "pass_success_count": len(pass_success) if COMPARE_AVAILABLE else None,
        "pass_at_1": pass_at_1,
        "compare_available": COMPARE_AVAILABLE,
        "compare_import_error": COMPARE_IMPORT_ERROR if not COMPARE_AVAILABLE else "",
        "checked_cases": checked,
        "exec_success_cases": exec_success,
        "output_success_cases": output_success,
        "pass_success_cases": pass_success if COMPARE_AVAILABLE else [],
        "missing_pred_cases": missing_pred,
        "missing_gt_cases": missing_gt,
        "dataset_xlsx": str(dataset_xlsx),
        "gt_root": str(gt_root),
        "output_root": str(output_root),
        "results_dir": str(results_dir),
        "case_prefix": args.case_prefix,
        "start_case": args.start_case,
        "end_case": args.end_case,
        "loose": args.loose,
    }

    json_path = eval_out / "sheetcopilot_eval_result.json"
    yaml_path = eval_out / "sheetcopilot_eval_result.yaml"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    yaml_path.write_text(yaml.dump(summary, allow_unicode=True), encoding="utf-8")

    print(json.dumps({
        "total": total,
        "exec_at_1": summary["exec_at_1"],
        "pass_at_1": summary["pass_at_1"],
        "compare_available": COMPARE_AVAILABLE,
        "eval_out": str(eval_out),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
