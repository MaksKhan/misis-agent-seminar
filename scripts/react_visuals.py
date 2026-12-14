"""Render the classroom ReAct runs and build the comparison examples."""

from html import escape

from IPython.display import HTML, display
from langchain_core.messages import AIMessage
from mistune import create_markdown

from support_seminar.model import json_object
from support_seminar.replies import rubles
from support_seminar.tools import CustomerTools, problem
from support_seminar.visuals import tool_result_summary as react_tool_summary

react_answer_markdown = create_markdown(escape=True)


def show_react_comparison(run, expected, *, observed_route="", expected_route="", expected_label="Эталонный ответ"):
    def card(title, text, route, border, tint):
        route_html = (
            f'<div style="font-size:13px;overflow-wrap:anywhere">{escape(route)}</div>' if route else ""
        )
        return (
            f'<section style="box-sizing:border-box;min-width:0;flex:1 1 320px;padding:12px 16px;'
            f'border-left:4px solid {border};border-radius:6px;background:{tint};'
            f'background:color-mix(in srgb,var(--vscode-editor-background,#fff) 90%,{border});">'
            f'<strong>{title}</strong>{react_answer_markdown(text)}{route_html}</section>'
        )

    actual = card("Ответ агента", run["reply"]["text"], observed_route, "#195b8a", "#f1f6fa")
    target = card(escape(expected_label), expected, expected_route, "#428363", "#eff7f1")
    display(HTML(
        f'<div style="max-width:1060px;font-size:15px;line-height:1.5;'
        f'color:var(--vscode-editor-foreground,#192c45)">'
        f'<p><strong>Клиент</strong> · {escape(run["question"])}</p>'
        f'<div style="display:flex;flex-wrap:wrap;gap:12px;align-items:stretch">{actual}{target}</div></div>'
    ))


def show_react_trace(run, *, json_block, collapsed=False, label="Трасса вызовов"):
    def details(label, payload):
        return (
            f'<details style="margin-top:6px"><summary style="cursor:pointer">'
            f'{escape(label)}</summary>{json_block(payload, compact=True)}</details>'
        )

    def row(title, text, more="", accent="#88a8d3"):
        return (
            f'<li style="border-left:3px solid {accent};padding:7px 12px;'
            f'margin:6px 0 6px 7px;background:var(--vscode-textCodeBlock-background,#f3f6fa);'
            f'border-radius:4px;color:var(--vscode-editor-foreground,#192c45)">'
            f'<strong>{escape(title)}</strong><div style="white-space:pre-wrap">{escape(text)}</div>{more}</li>'
        )

    rows = [row("Контекст сессии", f'{run["profile"]["user_id"]} · {run["profile"]["as_of"]}',
                details("Профиль с ID карт и счетов · доступные инструменты", {
                    "profile": run["profile"], "tools": run["tool_names"],
                }))]
    llm_calls = 0
    for event in run["events"]:
        kind = event["event"]
        if kind == "model":
            llm_calls += 1
            names = ", ".join(event["tools_requested"])
            usage = event["usage"]
            total_tokens = usage.get("total_tokens", "—")
            reasoning_tokens = usage.get("reasoning_tokens", "—")
            action = f"Запрошены инструменты · {names}" if names else "Модель завершила ход"
            caption = (
                f"{action} · {event['elapsed_ms']} мс · всего {total_tokens} ток."
                f" · reasoning {reasoning_tokens} ток."
            )
            payload = {"message_roles": event["message_roles"]}
            if explanation := event.get("tool_explanation"):
                payload["explanation"] = explanation
            payload["tool_calls"] = event.get("tool_calls")
            payload["usage"] = usage
            if "reply_text" in event:
                payload["reply"] = event["reply_text"]
            rows.append(row(f"LLM · вызов {llm_calls}", caption,
                            details("Роли сообщений и ответ модели", payload)))
        elif kind == "tool":
            rows.append(row(event["tool"], react_tool_summary(event), details("Аргументы и результат", {
                "arguments": event.get("arguments"), "result": event["result"],
            }), accent="#55a7a5"))

    rows.append(row("Ответ модели", run["reply"]["text"], accent="#40976c"))
    node_path = " → ".join(step["node"] for step in run["steps"])
    nodes = [{"node": step["node"], "updated_fields": list(step["update"])} for step in run["steps"]]
    trace = (
        f'<div style="max-width:980px;font-size:15px;line-height:1.46;'
        f'color:var(--vscode-editor-foreground,#192c45)">'
        f'<p><strong>Клиент</strong> · {escape(run["question"])}</p>'
        f'<ol style="padding-left:26px">{"".join(rows)}</ol>'
        f'<p><strong>Узлы LangGraph</strong> · <code>{escape(node_path)}</code></p>'
        f'{details("Поля состояния, обновлённые на каждом шаге", nodes)}</div>'
    )
    if collapsed:
        trace = f'<details style="margin-top:8px"><summary>{escape(label)}</summary>{trace}</details>'
    display(HTML(trace))


def react_trace_data(run):
    events = []
    steps = []
    roles = ["system", "user"]
    calls_by_id = {}
    for update in run["updates"]:
        for node, changes in update.items():
            steps.append({"node": node, "update": changes})
            for message in changes["messages"]:
                if isinstance(message, AIMessage):
                    metadata = message.response_metadata
                    raw_usage = metadata["usage"]
                    details = raw_usage.get("completion_tokens_details") or {}
                    usage = {
                        name: count for name, count in {
                            "input_tokens": raw_usage.get("prompt_tokens"),
                            "output_tokens": raw_usage.get("completion_tokens"),
                            "total_tokens": raw_usage.get("total_tokens"),
                            "reasoning_tokens": details.get("reasoning_tokens"),
                        }.items() if count is not None
                    }
                    calls_by_id.update({call["id"]: call for call in message.tool_calls})
                    event = {
                        "event": "model",
                        "tools_requested": [call["name"] for call in message.tool_calls],
                        "message_roles": list(roles),
                        "elapsed_ms": metadata["elapsed_ms"],
                        "usage": usage,
                    }
                    if message.tool_calls:
                        event["tool_calls"] = message.tool_calls
                        event["tool_explanation"] = message.content
                    else:
                        event["reply_text"] = message.content
                    events.append(event)
                    roles.append("assistant")
                else:
                    call = calls_by_id[message.tool_call_id]
                    result = (
                        problem("invalid_arguments", message.content)
                        if message.status == "error" else json_object(message.content)
                    )
                    events.append({
                        "event": "tool", "tool": message.name,
                        "arguments": call["args"], "result": result,
                    })
                    roles.append("tool")

    reply = events[-1]["reply_text"]
    return {**run, "steps": steps, "events": events, "reply": {"outcome": "answer", "text": reply}}


def pharmacy_expected_reply(profile, *, users, kb):
    bank = CustomerTools(users, profile["user_id"], profile["as_of"], kb)
    operations = bank.call("list_operations", {
        "user_id": bank.user_id, "date_from": "2026-12-06", "date_to": "2026-12-06",
    })["data"]
    sentences = ["Проверил обе покупки за 6 декабря."]
    for operation in operations:
        cashback = bank.call("get_cashback_status", {
            "user_id": bank.user_id,
            "operation_id": operation["operation_id"],
        })["data"]
        purchase = f'За покупку в аптеке «{operation["merchant"]}» на {rubles(operation["amount_minor"])}'
        if cashback["status"] == "credited":
            sentences.append(f"{purchase} начислили {rubles(cashback['amount_minor'])} кешбэка.")
        else:
            sentences.append(f"{purchase} кешбэк не начислили. {cashback['reason_text']}")
    return "\n\n".join(sentences)


def limit_route(run):
    tools = " → ".join(event["tool"] for event in run["events"] if event["event"] == "tool")
    usage = [event["usage"].get("total_tokens") for event in run["events"] if event["event"] == "model"]
    tokens = f"{sum(usage):,}".replace(",", " ") if usage and all(x is not None for x in usage) else "—"
    seconds = f'{run["elapsed_ms"] / 1000:.2f}'.replace(".", ",")
    return f"{tools} · {tokens} токенов · {seconds} с"
