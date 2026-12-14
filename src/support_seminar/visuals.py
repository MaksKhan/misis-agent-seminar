"""Figures and result views used in the seminar notebook."""
from collections import Counter

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .replies import STATUS_TEXT, rubles


COLORS = {"workflow": "#195b8a", "react": "#9b3c75"}
VERDICT_COLORS = {"pass": "#c8ebd8", "fail": "#f7d2d8", "error": "#ffebc4"}

INK = "#20324a"
GRID = "#dce5ef"


def tool_result_summary(event: dict) -> str:
    result = event["result"]
    if result["status"] != "ok":
        return result["status"]

    tool, data = event["tool"], result["data"]
    if tool == "list_operations":
        return ", ".join(
            f'{item.get("merchant", item["description"])} · {item["operation_id"]} · {rubles(item["amount_minor"])}'
            for item in data
        ) or "Операций не найдено"
    if tool == "get_cashback_status":
        reason = " · категория не была выбрана" if data.get("reason") == "category_not_selected" else ""
        return f'{data["operation_id"]} · {STATUS_TEXT[data["status"]]}{reason}'
    if tool == "get_cashback_categories":
        return f'{data["month"]} · {", ".join(data["categories"]) or "категории не выбраны"}'
    if tool == "get_cashback_limit":
        return f'{data["month"]} · осталось {rubles(data["remaining_minor"])}'
    if tool == "get_card_limits":
        kind = {"purchase": "покупки", "cash": "снятие наличных"}[data["kind"]]
        return f'Остаток лимита на {kind} · {rubles(data["remaining_minor"])}'
    if tool == "search_kb":
        return ", ".join(article["source"] for article in data) or "Статей не найдено"
    return "Получены данные клиента"


def classroom_figure(figure: go.Figure) -> go.Figure:
    """Apply readable defaults to the figures displayed in the seminar."""
    figure.update_layout(
        paper_bgcolor="#ffffff", plot_bgcolor="#f8fafd",
        font={"family": "Arial, sans-serif", "color": INK, "size": 15},
        title_font={"size": 20, "color": INK},
        legend_font={"size": 14, "color": INK},
        hoverlabel={"bgcolor": "#ffffff", "bordercolor": "#b4c5da", "font": {"color": INK, "size": 14}},
    )
    figure.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, tickfont={"size": 14}, automargin=True)
    figure.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, tickfont={"size": 14}, automargin=True)
    figure.update_annotations(font={"color": INK, "size": 15})

    return figure


def corpus_chart(articles) -> go.Figure:
    labels = {
        "cashback": "Кешбэк", "cards": "Карты", "savings": "Накопительные счета",
        "transfers": "Переводы", "payments": "Платежи", "service": "Обслуживание",
        "documents": "Документы", "delivery": "Доставка", "profile": "Профиль",
        "fees": "Комиссии",
    }
    counts = Counter(article.domain for article in articles)
    domains = sorted(counts, key=lambda domain: (-counts[domain], domain))
    colors = ["#195b8a" if domain in {"cashback", "cards", "savings"} else "#8ea6b8" for domain in domains]
    fig = go.Figure(go.Bar(
        y=[labels.get(domain, domain) for domain in domains], x=[counts[domain] for domain in domains],
        orientation="h", marker_color=colors, text=[counts[domain] for domain in domains],
        textposition="outside",
    ))
    fig.update_layout(
        title="Синтетический корпус по темам", height=355, template="plotly_white",
        xaxis={"title": "Статьи и редакции", "dtick": 2, "range": [0, max(counts.values()) + 2]},
        yaxis={"autorange": "reversed"}, margin={"l": 145, "r": 25, "t": 48, "b": 50},
    )
    return fig


def benchmark_overview(report: dict) -> go.Figure:
    """Compare architectures on the same set of benchmark cases."""
    from statistics import mean

    metrics = (
        ("Среднее время ответа", "с / ход", ".2f"),
        ("Среднее число токенов", "токены / кейс", ".0f"),
        ("Качество по бенчмарку", "доля pass", ".0%"),
        ("Среднее число вызовов инструментов", "вызовы / кейс", ".2f"),
    )
    architectures = report["manifest"]["architectures"]
    groups = {name: [row for row in report["results"] if row["architecture"] == name]
              for name in architectures}
    labels = {"workflow": "Workflow", "react": "ReAct"}
    fig = make_subplots(rows=2, cols=2, subplot_titles=[title for title, _, _ in metrics],
                        horizontal_spacing=.13, vertical_spacing=.24)

    for name, rows in groups.items():
        turn_times = [turn["elapsed_ms"] / 1_000 for row in rows for turn in row["turns"]
                      if turn.get("elapsed_ms") is not None]
        tokens = [row["total_tokens"] for row in rows if row.get("total_tokens") is not None]
        verdicts = [float(row["judge"]["verdict"] == "pass") for row in rows]
        calls = [row["tool_calls"] for row in rows if row.get("tool_calls") is not None]
        for index, (values, (_, unit, spec)) in enumerate(zip((turn_times, tokens, verdicts, calls), metrics, strict=True)):
            panel_row, panel_col = index // 2 + 1, index % 2 + 1
            value = mean(values) if values else 0
            label = format(value, spec) if values else "—"
            if index == 2 and values:
                label = f"{sum(verdicts):.0f}/{len(verdicts)} · {label}"
            fig.add_trace(go.Bar(
                x=[labels.get(name, name)], y=[value], marker_color=COLORS.get(name, "#536478"),
                text=[label], textposition="outside", cliponaxis=False,
                customdata=[[label, len(values)]],
                hovertemplate=f"%{{x}} · %{{customdata[0]}}<br>{unit}, наблюдений: %{{customdata[1]}}<extra></extra>",
                showlegend=False,
            ), row=panel_row, col=panel_col)

    fig.update_layout(height=502, template="plotly_white", bargap=.46,
                      margin={"l": 58, "r": 28, "t": 42, "b": 38})
    for index, (_, unit, _) in enumerate(metrics):
        panel_row, panel_col = index // 2 + 1, index % 2 + 1
        fig.update_yaxes(title_text=unit, rangemode="tozero", row=panel_row, col=panel_col)
        fig.update_xaxes(categoryorder="array", categoryarray=[labels.get(name, name) for name in architectures],
                         row=panel_row, col=panel_col)
    fig.update_yaxes(range=[0, 1.17], tickformat=".0%", tickvals=[0, .25, .5, .75, 1], row=2, col=1)
    return fig


# Shared styling for the human-readable case and trace views.
CASE_GRID = "display:flex;flex-wrap:wrap;gap:10px;"
CASE_CARD = (
    "box-sizing:border-box;flex:1 1 280px;min-width:0;padding:11px 13px;border:1px solid #cedbe8;"
    "border-radius:8px;background:#f6f9fd;color:#20324a;overflow-wrap:anywhere;"
)
CASE_LABELS = {"workflow": "Workflow", "react": "ReAct"}
CASE_OUTCOMES = {
    "answer": "Ответ", "clarify": "Уточнение", "handoff": "Передача оператору", "error": "Ошибка выполнения",
}


# The saved benchmark contains traces recorded before these nodes were renamed.
WORKFLOW_TRACE_NAMES = {
    "policy": "kb",
    "search_policy": "search_kb",
    "answer_policy": "answer_from_kb",
    "workflow_policy_answer": "workflow_kb_answer",
    "invalid_policy_evidence": "invalid_kb_evidence",
}


def _workflow_trace_labels(value, field=None):
    if isinstance(value, dict):
        return {key: _workflow_trace_labels(item, key) for key, item in value.items()}
    if isinstance(value, list):
        return [_workflow_trace_labels(item, field) for item in value]
    if field in {"node", "nodes", "next", "route", "schema", "reason"} and isinstance(value, str):
        return WORKFLOW_TRACE_NAMES.get(value, value)
    return value


def _benchmark_trace_html(row: dict) -> str:
    from html import escape
    import json

    def payload(value) -> str:
        return ('<pre style="margin:4px 0 6px;padding:7px;background:#eef4fb;'
                'white-space:pre-wrap;overflow-wrap:anywhere;max-height:270px;overflow:auto;">'
                f'{escape(json.dumps(value, ensure_ascii=False, indent=2))}</pre>')

    trace = []
    event_names = {
        "model": "Вызов LLM", "route": "Выбор маршрута", "run_error": "Ошибка выполнения",
        "finish": "Завершение хода",
    }
    for number, turn in enumerate(row["turns"], start=1):
        events = []
        for event in turn["trace"]:
            kind = event["event"]
            if kind == "start":
                continue
            details = {key: value for key, value in event.items() if key != "event"}
            if kind == "tool":
                outcome = event.get("result", {}).get("status")
                label = event["tool"] + (f" · {outcome}" if outcome else "")
                details = {"arguments": event["arguments"], "result": event["result"]}
            else:
                label = event_names.get(kind, kind)
            if row["architecture"] == "workflow" and kind != "tool":
                details = _workflow_trace_labels(details)
            if event.get("elapsed_ms") is not None:
                label += f" · {event['elapsed_ms']} мс"
            events.append(
                '<li style="margin:3px 0;"><details>'
                f'<summary style="cursor:pointer;">{escape(label)}</summary>{payload(details)}'
                '</details></li>'
            )
        lines = ('<ol style="margin:4px 0 8px;padding-left:22px;">' + "".join(events) + "</ol>"
                 if events else "<p>События не записаны.</p>")
        trace.append(f"<strong>Ход {number}</strong>{lines}")
    return "".join(trace)


def benchmark_case_html(case: dict, rows: list[dict]) -> str:
    """Show one case turn by turn, with optional details from the recorded runs."""
    from html import escape
    from itertools import zip_longest

    by_architecture = {row["architecture"]: row for row in rows}
    if not by_architecture:
        return f"<p>Для кейса <code>{escape(case['case_id'])}</code> отчёта нет.</p>"

    def card(title, body, *, color="#8aa1bb"):
        return (f'<div style="{CASE_CARD}border-top:3px solid {color};">'
                f'<strong style="display:block;margin-bottom:4px;">{title}</strong>{body}</div>')

    def answer(row, index):
        if index >= len(row["turns"]):
            return "Ответ на этот ход отсутствует."
        turn = row["turns"][index]
        outcome = CASE_OUTCOMES.get(turn.get("outcome"), turn.get("outcome")) or "Исход не определён"
        return (f'<div style="white-space:pre-wrap;">{escape(turn["text"])}</div>'
                f'<div style="margin-top:5px;color:#4b627a;">{escape(outcome)}</div>')

    verdicts = []
    traces = []
    for name, row in by_architecture.items():
        title = CASE_LABELS.get(name, name)
        judge = row["judge"]
        verdict = judge["verdict"]
        background = VERDICT_COLORS.get(verdict, "#e5edf7")
        raw = judge.get("raw_verdict", judge)
        comment = f'<div style="margin-top:6px;"><strong>Комментарий судьи.</strong> {escape(raw["reason"])}</div>'
        if raw["verdict"] != verdict:
            comment += f'<div style="margin-top:5px;"><strong>Итоговая проверка.</strong> {escape(judge["reason"])}</div>'
        badges = (f'<span style="padding:2px 7px;border-radius:4px;background:{background};">'
                  f'{escape(verdict.upper())}</span>')
        verdicts.append(card(f"{escape(title)} · {badges}", comment, color=COLORS.get(name, "#8aa1bb")))
        traces.append(card(escape(title), _benchmark_trace_html(row), color=COLORS.get(name, "#8aa1bb")))

    turn_blocks = []
    max_turns = max(len(row["turns"]) for row in rows)
    for number, (question, expected, _) in enumerate(zip_longest(
            case["turns"], case["expected"], range(max_turns), fillvalue=""), start=1):
        answers = [card(escape(CASE_LABELS.get(name, name)), answer(row, number - 1),
                        color=COLORS.get(name, "#8aa1bb"))
                   for name, row in by_architecture.items()]
        turn_blocks.append(
            f'<section style="margin:12px 0;">'
            f'<div style="margin-bottom:5px;"><strong>Ход {number} · клиент.</strong> {escape(question)}</div>'
            f'<div style="margin-bottom:7px;"><strong>Эталон.</strong> {escape(expected)}</div>'
            f'<div style="{CASE_GRID}">{"".join(answers)}</div></section>'
        )

    return (
        '<div style="max-width:1100px;color:#20324a;line-height:1.5;">'
        f'<div style="margin:9px 0;"><strong>Кейс</strong> · <code>{escape(case["case_id"])}</code></div>'
        f'{"".join(turn_blocks)}'
        '<div style="margin:11px 0 5px;"><strong>Итог кейса</strong></div>'
        f'<div style="{CASE_GRID}">{"".join(verdicts)}</div>'
        '<details style="margin:12px 0;"><summary style="cursor:pointer;font-weight:700;">'
        'Показать траектории и вызовы инструментов</summary>'
        f'<div style="margin-top:7px;{CASE_GRID}">{"".join(traces)}</div></details></div>'
    )
