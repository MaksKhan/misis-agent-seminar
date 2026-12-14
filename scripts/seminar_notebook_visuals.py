"""Render the classroom API, tool, and Workflow examples."""

import json
from html import escape

from IPython.display import HTML, Markdown, display
from mistune import create_markdown

from support_seminar.visuals import classroom_figure


PANEL_STYLE = (
    "box-sizing:border-box;white-space:pre-wrap;overflow-wrap:anywhere;margin:5px 0 0;padding:13px 16px;"
    "background:#f3f6fa;background:color-mix(in srgb,var(--vscode-editor-background,#fff) 91%,#91a9c7);"
    "color:var(--vscode-editor-foreground,#192c45);"
    "border:1px solid #ced8e6;border-color:color-mix(in srgb,var(--vscode-editor-background,#fff) 64%,#899db7);"
    "border-radius:8px;font-size:14px;line-height:1.6;tab-size:2"
)
PANEL_TITLE = "display:block;color:var(--vscode-editor-foreground,#253952);font-size:14px;font-weight:700"


def show(figure):
    classroom_figure(figure).show(renderer="plotly_mimetype", config={"displayModeBar": False})


def text_panel(value, *, compact=False):
    style = PANEL_STYLE + (";font-size:12px;line-height:1.5" if compact else "")
    return f'<pre style="{style}">{escape(value)}</pre>'


def json_block(value, *, compact=False):
    return text_panel(json.dumps(value, ensure_ascii=False, indent=2), compact=compact)


def wire_panels(panels, height=420, *, compact=False):
    columns = []
    title_style = PANEL_TITLE + (";font-size:12px" if compact else "")
    for title, payload in panels:
        body = (text_panel(payload, compact=compact) if isinstance(payload, str)
                else json_block(payload, compact=compact))
        columns.append(f'<section style="min-width:0"><strong style="{title_style}">{escape(title)}</strong>'
                       f'<div style="max-height:{height}px;overflow:auto">{body}</div></section>')
    display(HTML('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,355px),1fr));'
                 f'gap:16px">{"".join(columns)}</div>'))



def intro_message(response):
    message = response["choices"][0]["message"]
    visible = {key: message[key] for key in ("role", "content") if key in message}
    if message.get("tool_calls"):
        visible["tool_calls"] = [
            {key: call[key] for key in ("id", "type", "function")}
            for call in message["tool_calls"]
        ]
    return visible


def intro_response(response):
    return {"choices": [{
        "message": intro_message(response),
        "finish_reason": response["choices"][0]["finish_reason"],
    }]}


def show_tool_description(tool_spec):
    description = tool_spec["function"]["description"]
    display(Markdown(f"**Описание для LLM**\n\n> {description}"))


def show_tool_result(result):
    display(HTML(json_block(result)))


def show_tool_specs(tool_specs):
    rows = []
    for definition in tool_specs.values():
        function = definition["function"]
        arguments = ", ".join(function["parameters"]["properties"])
        rows.append(
            f'<tr><th scope="row"><code>{escape(function["name"])}</code></th>'
            f'<td>{escape(arguments)}</td><td>{escape(function["description"])}</td></tr>'
        )

    display(HTML(f'''
        <div style="width:100%;overflow:auto;color:var(--vscode-editor-foreground,#192c45)">
            <table style="border-collapse:collapse;min-width:620px;width:100%;text-align:left;
                          line-height:1.5;font-size:14px;overflow-wrap:anywhere">
                <colgroup><col style="width:23%"><col style="width:22%"><col style="width:55%"></colgroup>
                <thead style="background:var(--vscode-textCodeBlock-background,#e5edf7)">
                    <tr><th scope="col">Инструмент</th><th scope="col">Аргументы</th>
                        <th scope="col">Описание для LLM</th></tr>
                </thead>
                <tbody style="background:color-mix(in srgb,var(--vscode-editor-background,#fff) 95%,#91a9c7)">
                    {''.join(rows)}
                </tbody>
            </table>
        </div>
    '''))


def readable_request(request):
    # Показываем содержимое tool content как JSON, сохраняя строку в истории запроса.
    messages = [
        {**message, "content": json.loads(message["content"])}
        if message["role"] == "tool" else message
        for message in request["messages"]
    ]
    return {**request, "messages": messages}


answer_markdown = create_markdown(escape=True)


def show_agent_answer(question, answer):
    body = answer_markdown(answer)
    display(HTML(f'''
        <section style="box-sizing:border-box;max-width:980px;margin:14px 0 24px;padding:16px 22px;
                        background:#eef8f2;background:color-mix(in srgb,var(--vscode-editor-background,#fff) 88%,#72c69f);
                        color:var(--vscode-editor-foreground,#173729);
                        border:1px solid #b9dbca;border-color:color-mix(in srgb,var(--vscode-editor-background,#fff) 62%,#54a485);
                        border-left:5px solid #278360;border-radius:10px;font-size:16px;
                        line-height:1.6;overflow-wrap:anywhere">
            <div style="margin:0 0 14px;padding-bottom:12px;border-bottom:1px solid #b9dbca;
                        border-color:color-mix(in srgb,var(--vscode-editor-background,#fff) 62%,#54a485)">
                <div style="font-size:15px;font-weight:700;margin-bottom:4px">Вопрос клиента</div>
                <div style="white-space:pre-wrap">{escape(question)}</div>
            </div>
            <div style="color:var(--vscode-editor-foreground,#145a3d);font-size:15px;font-weight:700;margin:0 0 8px">Ответ агента</div>
            <div>{body}</div>
        </section>
    '''))


TOOL_ACTIONS = {
    "list_operations": "поиск операций",
    "get_cashback_status": "проверка кешбэка по ID",
    "search_kb": "поиск условий акции",
}
TOOL_RESULTS = {
    "list_operations": "Список операций",
    "get_cashback_status": "Статус кешбэка",
    "search_kb": "Фрагменты из базы знаний",
}


def show_exchange_heading(history, calls, executed_tools):
    if history[-1]["role"] == "user":
        origin = ("Системный промпт + первый вопрос пользователя" if len(history) == 2
                  else "Уточнение пользователя + история диалога")
    else:
        origin = TOOL_RESULTS.get(executed_tools[-1]["name"], "Результат инструмента")
    actions = [TOOL_ACTIONS.get(call["function"]["name"], call["function"]["name"]) for call in calls]
    destination = ", ".join(actions) or "ответ пользователю"
    roles = " → ".join(message["role"] for message in history)
    display(HTML(f'''
        <div style="margin:14px 0 9px;color:var(--vscode-editor-foreground,#253952)">
            <div style="font-size:1em;font-weight:600;line-height:1.45">{escape(f"{origin} → {destination}")}</div>
            <code style="display:inline-block;margin-top:5px;padding:3px 7px;border-radius:5px;
                         font-size:.92em;font-weight:500;line-height:1.5;white-space:pre-wrap;
                         overflow-wrap:anywhere;color:inherit;
                         background:var(--vscode-textCodeBlock-background,#eaf0f8)">{escape(roles)}</code>
        </div>
    '''))


WORKFLOW_NODE_TITLES = {
    "router": "Модель разбирает запрос",
    "dispatch": "Диспетчер выбирает следующий шаг",
    "cashback": "Возврат результата из подграфа",
    "find_purchase": "Поиск покупки клиента",
    "cashback_status": "Проверка кешбэка по покупке",
    "lookup_cashback_rule": "Поиск применимого правила",
    "explain_cashback": "Модель подбирает пояснение по правилу",
    "search_kb": "Поиск статей в базе знаний",
    "answer_from_kb": "Модель отвечает по найденным источникам",
    "categories": "Проверка выбранных категорий",
    "personal": "Определение карты или счёта по профилю",
    "save_result": "Сохранение исхода задачи",
    "finish": "Сборка ответа",
}
WORKFLOW_TASK_TITLES = {
    "kb": "Ответ по базе знаний",
    "cashback": "Кешбэк по покупке",
    "categories": "Выбранные категории",
    "card": "Лимит по карте",
    "savings": "Ставка по счёту",
}
WORKFLOW_BLOCK_REASONS = {
    "operation": "Нужно уточнить, о какой покупке идёт речь.",
    "card": "Нужно уточнить, по какой карте проверить лимит.",
    "account": "Нужно уточнить, по какому счёту проверить ставку.",
    "limit_kind": "Нужно уточнить, интересует лимит на покупки или на снятие.",
    "request": "Нужно уточнить, что именно хочет проверить клиент.",
    "tool_unavailable": "Сервис данных недоступен.",
    "missing_evidence": "Для ответа недостаточно подтверждённых данных.",
    "model_error": "Модель завершила вызов с ошибкой.",
    "no_cashback_rule": "Подтверждённый статус остаётся в ответе. Применимое правило не найдено.",
    "cashback_template": "В ответ идёт подтверждённый статус по шаблону.",
    "invalid_kb_evidence": "Для ответа не удалось подтвердить ссылки на источники.",
}


def workflow_task_title(task):
    route = task["route"]
    if route == "card" and task.get("kind"):
        return {"cash": "Лимит снятия наличных", "purchase": "Лимит на покупки"}[task["kind"]]
    if route == "categories" and task.get("month"):
        return f'Выбранные категории за {task["month"]}'
    return WORKFLOW_TASK_TITLES[route]


def workflow_step_summary(step):
    node, tasks = step["node"], step["tasks"]
    detail = step.get("detail") or {}
    result = step.get("result") or {}
    if node == "router":
        if detail.get("error"):
            return WORKFLOW_BLOCK_REASONS["model_error"]
        return ("Модель разобрала реплику, код сформировал очередь."
                if tasks else "Готовых задач для этого хода нет.")
    if node == "dispatch":
        if not tasks:
            return "В очереди не осталось готовых задач. Диспетчер передаёт управление сборке ответа."
        return f'Диспетчер берёт первую задачу в очереди — «{workflow_task_title(tasks[0])}».'
    if node == "save_result":
        return {
            "answer": "Готовая часть сохранена. Диспетчер берёт следующую задачу.",
            "clarify": "Эта задача ждёт уточнения. Остальные готовые задачи остаются в очереди.",
            "handoff": "Причина передачи оператору сохранена. Граф продолжает остальные задачи.",
        }.get(detail.get("outcome"), "")
    if node == "finish":
        return "Граф собирает готовые ответы, уточнения и сообщения о передаче оператору."
    if node == "find_purchase" and detail.get("operation_id"):
        return f'Граф нашёл одну покупку и записал её ID {detail["operation_id"]}.'
    reason = result.get("reason") or detail.get("reason")
    if reason in WORKFLOW_BLOCK_REASONS:
        return WORKFLOW_BLOCK_REASONS[reason]
    if result.get("text"):
        return result["text"]
    if node == "lookup_cashback_rule":
        return "По данным операции найдено правило, которое можно показать клиенту."
    if node == "search_kb":
        return "Модель получит найденные документы и вопрос об общем правиле."
    return WORKFLOW_BLOCK_REASONS["model_error"] if detail.get("error") else ""


def workflow_trace_html(steps: list[dict]) -> str:
    def details(label, payload):
        return (
            f'<details style="margin-top:5px"><summary style="cursor:pointer">{escape(label)}</summary>'
            f'<div style="max-height:240px;overflow:auto">{json_block(payload, compact=True)}</div></details>'
        )

    rows = []
    previous_queue = None
    for index, step in enumerate(steps):
        node, tasks = step["node"], step["tasks"]
        detail = step.get("detail") or {}
        next_step = steps[index + 1] if index + 1 < len(steps) else None
        next_node = detail.get("next") or (next_step and next_step["path"])
        summary = workflow_step_summary(step)
        more = ""
        if step.get("task_id") and node not in {"router", "finish"}:
            more += f'<div>Задача · <code>{escape(step["task_id"])}</code></div>'
        if next_node:
            more += f'<div>Дальше → <code>{escape(next_node)}</code></div>'
        queue_state = (tasks, step["waiting"])
        if queue_state != previous_queue:
            queue = " → ".join(workflow_task_title(task) for task in tasks) or "пуста"
            more += f'<div style="margin-top:4px"><strong>Очередь</strong> · {escape(queue)}</div>'
            if step["waiting"]:
                more += f'<div>Ждут уточнения · {escape(", ".join(step["waiting"]))}</div>'
        previous_queue = queue_state
        if node == "dispatch" and next_node:
            more += details("Переход · JSON", {"from": step["path"], "to": next_node, **detail})
        elif detail.get("model"):
            model_call = step.get("model_call") or {}
            if "request" in model_call:
                more += details("Запрос к модели · JSON", model_call["request"])
            if "response" in model_call:
                more += details("Ответ модели · JSON", model_call["response"])
            tokens = (detail.get("usage") or {}).get("total_tokens")
            if detail.get("parsed") is not None:
                label = "Разобранный план" if node == "router" else "Разобранный ответ модели"
                if tokens is not None:
                    label += f" · {tokens} ток."
                more += details(label, detail["parsed"])
                if detail.get("reason"):
                    more += details("Исход проверки · JSON", {"reason": detail["reason"]})
            else:
                more += details("Ошибка разбора или вызова", detail)
        elif "tool" in detail:
            more += (
                f'<div style="margin-top:4px">Инструмент · <code>{escape(detail["tool"])}</code></div>'
                + details("Аргументы вызова · JSON", detail["arguments"])
                + details("Результат вызова · JSON", detail["result"])
            )
        elif "options" in detail:
            more += details("Карты или счета из профиля · JSON", detail["options"])
        elif detail:
            more += details("Данные шага · JSON", detail)
        elif step.get("reply"):
            more += details("Ответ графа · JSON", step["reply"])

        accent = "#55a7a5" if "tool" in detail else "#88a8d3"
        title = WORKFLOW_NODE_TITLES[node]
        rows.append(
            f'<li style="border-left:3px solid {accent};padding:9px 12px;margin:8px 0;'
            'border-radius:6px;line-height:1.5;overflow-wrap:anywhere;'
            'background:var(--vscode-textCodeBlock-background,#f3f6fa)">'
            f'<strong>{escape(title)}</strong> · <code>{escape(step["path"])}</code>'
            f'<div>{escape(summary)}</div>{more}</li>'
        )

    if not rows:
        return ""
    return (
        '<section aria-label="Шаги графа" style="margin-top:14px;max-width:980px">'
        '<strong>Что сделал граф шаг за шагом</strong>'
        '<ol style="margin-top:8px;padding-left:26px">' + "".join(rows) + "</ol></section>"
    )


def show_workflow_example(turns, expected):
    for turn, target in zip(turns, expected):
        def card(label, value, border):
            return (
                f'<div style="flex:1 1 290px;min-width:0;border-left:3px solid {border};padding:8px 12px">'
                f'<strong>{label}</strong>{text_panel(value, compact=True)}</div>'
            )

        actual = turn["reply"]["text"]
        expected_card = card("Ожидаемый ответ", target, "#428363")
        actual_card = card("Ответ агента", actual, "#688ab7")
        display(HTML(
            f'<p><strong>Клиент</strong> · {escape(turn["question"])}</p>'
            f'<div style="display:flex;flex-wrap:wrap;gap:10px">{actual_card}{expected_card}</div>'
            f'{workflow_trace_html(turn["steps"])}'
        ))
