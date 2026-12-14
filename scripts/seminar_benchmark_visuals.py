"""Display the classroom benchmark without layout or widget code in the notebook."""

from html import escape

import ipywidgets as widgets
from IPython.display import HTML, display

from support_seminar.benchmark import benchmark_run_labels
from support_seminar.visuals import benchmark_case_html, benchmark_overview


def show_benchmark_runs(report):
    if labels := benchmark_run_labels(report):
        text = "<br>".join(escape(label) for label in labels)
        display(HTML(f'<div style="margin:8px 0;color:#42617b;line-height:1.5">{text}</div>'))


def show_answer_examples(rows):
    score_badges = {
        1: ("1 · совпадает по смыслу", "#e6f4ed", "#15583f"),
        0: ("0 · есть расхождение", "#fbebe9", "#8b2d29"),
        None: ("Судья не выставил балл", "#eef2f6", "#45566a"),
    }
    cards = []
    for row in rows:
        label, background, color = score_badges[row["score"]]
        cards.append(
            '<section style="margin:10px 0;padding:13px 16px;border:1px solid #c6d3e2;'
            'border-radius:9px;background:#f8fafc;color:#172f46;">'
            f'<div style="margin-bottom:5px;"><strong>{escape(row["question"])}</strong></div>'
            f'<div><strong>Эталон.</strong> {escape(row["golden-answer"])}</div>'
            f'<div><strong>Ответ агента.</strong> {escape(row["agent_answer"])}</div>'
            f'<div style="margin-top:8px;"><strong style="display:inline-block;padding:2px 8px;'
            f'border-radius:4px;background:{background};color:{color};">{label}</strong> '
            f'{escape(row["reason"])}</div></section>'
        )
    display(HTML('<div style="max-width:900px;line-height:1.45;">' + "".join(cards) + "</div>"))


def show_case_picker(cases, report, *, default_case="cash-month"):
    case_views = {
        case_id: benchmark_case_html(
            cases[case_id], [row for row in report["results"] if row["case_id"] == case_id],
        )
        for case_id in report["manifest"]["started_case_ids"]
    }
    if not case_views:
        return
    default_case = default_case if default_case in case_views else next(iter(case_views))
    picker = widgets.Dropdown(options=list(case_views), value=default_case, description="Кейс")
    case_input = widgets.Text(placeholder="Например, cash-clarify", description="ID кейса", continuous_update=False)
    button = widgets.Button(description="Открыть", button_style="primary")
    message = widgets.HTML()
    panel = widgets.Stack(
        children=[widgets.HTML(value=html) for html in case_views.values()], selected_index=picker.index,
    )
    link = widgets.jslink((picker, "index"), (panel, "selected_index"))

    def select_case(change):
        panel.selected_index = change["new"]
        message.value = ""

    def open_case(_):
        case_id = case_input.value.strip().lower()
        if case_id in case_views:
            picker.value = case_id
            message.value = ""
        else:
            message.value = '<span role="status">Кейс не найден. Проверь ID или выбери его из списка.</span>'

    picker.observe(select_case, names="index")
    button.on_click(open_case)
    case_input.observe(open_case, names="value")
    controls = widgets.Box([picker, case_input, button],
                           layout=widgets.Layout(display="flex", flex_flow="row wrap", grid_gap="4px"))
    explorer = widgets.VBox([controls, message, panel])
    # HTML-фолбэк сохраняет раскрывающиеся кейсы в просмотрщиках без поддержки виджетов.
    static_cases = "".join(
        f'<details name="benchmark-cases"{" open" if case_id == default_case else ""} style="margin:5px 0;">'
        f'<summary style="cursor:pointer;"><code>{escape(case_id)}</code></summary>{html}</details>'
        for case_id, html in case_views.items()
    )
    display({**explorer._repr_mimebundle_(), "text/html": static_cases}, raw=True)
