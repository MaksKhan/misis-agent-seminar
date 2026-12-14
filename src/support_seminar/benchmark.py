"""Write and summarize reports from the notebook benchmark."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo


def judge_input(case: dict, result: dict) -> dict:
    return {
        "expected_by_turn": case["expected"],
        "reference_sources": case["reference_sources"],
        "dialogue": [
            {
                "user": turn["question"], "assistant": turn["text"], "outcome": turn["outcome"],
                "tools": [
                    {"tool": event["tool"], "result": event["result"]}
                    for event in turn["trace"] if event["event"] == "tool"
                ],
            }
            for turn in result["turns"]
        ],
    }


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def median_available(values: list) -> int | None:
    return round(median(values)) if values and all(value is not None for value in values) else None


def summarize(results: list[dict]) -> list[dict]:
    summary = []
    for architecture in dict.fromkeys(row["architecture"] for row in results):
        rows = [row for row in results if row["architecture"] == architecture]
        summary.append({
            "architecture": architecture,
            "cases": len(rows),
            "passed": sum(row["judge"]["verdict"] == "pass" for row in rows),
            "judge_errors": sum(row["judge"]["verdict"] == "error" for row in rows),
            "median_turn_ms": median_available([turn["elapsed_ms"] for row in rows for turn in row["turns"]]),
            "median_case_tokens": median_available([row["total_tokens"] for row in rows]),
            "median_tool_calls": median_available([row["tool_calls"] for row in rows]),
        })
    return summary


def benchmark_run_labels(report: dict) -> list[str]:
    manifest = report["manifest"]
    runs = manifest.get("architecture_runs", {})
    model_pairs = {(run.get("agent_model"), run.get("judge_model")) for run in runs.values()}
    names = {"workflow": "Workflow", "react": "ReAct"}
    labels = []
    for mode in manifest["architectures"]:
        run = runs.get(mode)
        if not run or not run.get("recorded_at"):
            continue
        start = datetime.fromisoformat(run["recorded_at"]).astimezone(ZoneInfo("Europe/Moscow"))
        label = f"{names.get(mode, mode)} · {start:%d.%m.%Y %H:%M} МСК"
        if len(model_pairs) > 1:
            label += f" · агент {run['agent_model']} · судья {run['judge_model']}"
        labels.append(label)
    return labels


def markdown(report: dict) -> str:
    config = report["manifest"]
    lines = ["# Агент банковской поддержки", ""]
    runs = config.get("architecture_runs", {})
    model_pairs = {(run.get("agent_model"), run.get("judge_model")) for run in runs.values()}
    if len(model_pairs) <= 1:
        lines += [f"Модель агента — {config['agent_model']}. Модель судьи — {config['judge_model']}.", ""]
    if labels := benchmark_run_labels(report):
        lines += [*(f"- {label}" for label in labels), ""]
    lines += [
        "Кейсы используются и для отладки, и для учебного сравнения.", "",
        "| Режим | Pass / кейсы | Ошибки судьи | Медиана хода, мс | Медиана токенов на кейс | Медиана вызовов инструментов |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in summarize(report["results"]):
        tokens = row["median_case_tokens"] if row["median_case_tokens"] is not None else "—"
        lines.append(
            f"| {row['architecture']} | {row['passed']}/{row['cases']} | {row['judge_errors']} | "
            f"{row['median_turn_ms']} | {tokens} | {row['median_tool_calls']} |"
        )
    lines += [
        "", "## Кейсы", "",
        "| Кейс | Режим | Вердикт | Причина | Время, мс | Токены |",
        "|---|---|---|---|---:|---:|",
    ]
    for row in report["results"]:
        reason = " ".join(row["judge"]["reason"].split()).replace("|", r"\|")
        tokens = row["total_tokens"] if row["total_tokens"] is not None else "—"
        lines.append(
            f"| {row['case_id']} | {row['architecture']} | {row['judge']['verdict']} | "
            f"{reason} | {row['elapsed_ms']} | {tokens} |"
        )
    tags = sorted({tag for row in report["results"] for tag in row["tags"]})
    lines += ["", "## По тегам", "", "| Тег | Режим | Pass / кейсы |", "|---|---|---:|"]
    for tag in tags:
        for group in summarize([row for row in report["results"] if tag in row["tags"]]):
            lines.append(f"| {tag} | {group['architecture']} | {group['passed']}/{group['cases']} |")
    judge_tokens = [row["judge"]["usage"].get("total_tokens") for row in report["results"]]
    token_display = sum(judge_tokens) if all(isinstance(value, int) for value in judge_tokens) else "—"
    judge_ms = sum(row["judge"]["elapsed_ms"] for row in report["results"])
    lines += ["", f"Судья отдельно — {judge_ms} мс, токены {token_display}.", ""]
    return "\n".join(lines)


def write_report(report: dict, directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    raw, readable = directory / "benchmark.json", directory / "benchmark.md"
    raw.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    readable.write_text(markdown(report), encoding="utf-8")
    return raw, readable
