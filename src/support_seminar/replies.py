"""Format confirmed Workflow facts and operator referrals."""
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .tools import LimitKind


CashbackStatus = Literal["pending", "credited", "ineligible", "reversed"]


class CashbackClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: str
    status: CashbackStatus


class CardRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    card_id: str
    kind: LimitKind


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["answer", "handoff"]
    cashback: CashbackClaim | None = None
    card: CardRef | None = None
    account_id: str | None = None
    categories_month: str | None = None
    reason: Literal["tool_unavailable", "unsupported_status", "missing_evidence", "model_error"] | None = None


STATUS_TEXT = {
    "pending": "ожидает начисления",
    "credited": "начислен",
    "ineligible": "не предусмотрен",
    "reversed": "сторнирован",
}


def confirmed(evidence: list[dict], tool: str) -> list:
    return [
        event["result"]["data"] for event in evidence
        if event["tool"] == tool and event["result"]["status"] == "ok"
    ]


def rubles(minor: int) -> str:
    whole, cents = divmod(minor, 100)
    number = f"{whole:,}".replace(",", " ")
    return f"{number},{cents:02d} ₽" if cents else f"{number} ₽"


def render(draft: Draft, evidence: list[dict]) -> tuple[dict, str | None]:
    if draft.outcome == "handoff":
        reasons = {
            "tool_unavailable": "Сейчас сервис данных недоступен. Для проверки понадобится оператор поддержки.",
            "unsupported_status": "Статус операции пока не удалось подтвердить. Для проверки понадобится оператор поддержки.",
            "missing_evidence": "Полученных данных недостаточно. Для проверки понадобится оператор поддержки.",
            "model_error": "Запрос не удалось обработать. Для проверки понадобится оператор поддержки.",
        }
        return {"outcome": "handoff", "text": reasons[draft.reason or "missing_evidence"]}, None

    parts = []
    if claim := draft.cashback:
        matched = next((
            item for item in reversed(confirmed(evidence, "get_cashback_status"))
            if item["operation_id"] == claim.operation_id and item["status"] == claim.status
        ), None)
        if not matched:
            reply, _ = render(Draft(outcome="handoff", reason="unsupported_status"), evidence)
            return reply, "unsupported_status"
        text = f"Кешбэк по операции {claim.operation_id} {STATUS_TEXT[claim.status]}."
        if matched.get("amount_minor") is not None:
            text += f" Сумма {rubles(matched['amount_minor'])}."
        if matched.get("expected_on"):
            text += f" Ожидаемая дата {matched['expected_on']}."
        if matched.get("reason") == "category_not_selected":
            text += " Категория покупки не была выбрана на этот месяц."
        if matched.get("reason") == "below_minimum_amount":
            purchase = rubles(matched["purchase_amount_minor"])
            minimum = rubles(matched["minimum_amount_minor"])
            text += f" Условия акции не выполнены. Сумма покупки — {purchase}, минимальная сумма — {minimum}."
        parts.append(text)

    if card := draft.card:
        limit = next((
            item for item in reversed(confirmed(evidence, "get_card_limits"))
            if (item["card_id"], item["kind"]) == (card.card_id, card.kind)
        ), None)
        if limit:
            purpose = "снятие наличных" if card.kind == "cash" else "покупки"
            parts.append(f"Остаток лимита на {purpose} {limit['period']} — {rubles(limit['remaining_minor'])}.")

    if draft.account_id:
        account = next((
            item for item in reversed(confirmed(evidence, "get_savings_account_details"))
            if item["account_id"] == draft.account_id
        ), None)
        if account:
            rate = f"{account['rate_bps'] / 100:g}".replace(".", ",")
            parts.append(f"Текущая ставка по счёту «{account['name']}» — {rate}%. {account['condition'].capitalize()}.")

    if draft.categories_month:
        record = next((
            item for item in reversed(confirmed(evidence, "get_cashback_categories"))
            if item["month"] == draft.categories_month
        ), None)
        if record:
            categories = ", ".join(record["categories"]) or "категории не выбраны"
            parts.append(f"Выбранные категории за {record['month']}: {categories}.")

    if not parts:
        return render(Draft(outcome="handoff", reason="missing_evidence"), evidence)
    return {"outcome": "answer", "text": "\n".join(parts)}, None
