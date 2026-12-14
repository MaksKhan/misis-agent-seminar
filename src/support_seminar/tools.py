"""Read-only bank tools scoped to the authenticated synthetic customer."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .kb import DATA, KnowledgeBase


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(min_length=1, description="ID клиента из контекста текущей сессии")


class Search(Arguments):
    query: str = Field(min_length=1, max_length=450)


class Operations(Arguments):
    date_from: date
    date_to: date
    amount_minor: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def valid_interval(self):
        if self.date_to < self.date_from:
            raise ValueError("date_to must be on or after date_from")
        return self


class Cashback(Arguments):
    operation_id: str


class Categories(Arguments):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


LimitKind = Literal["cash", "purchase"]


class CardLimits(Arguments):
    card_id: str
    kind: LimitKind


class SavingsDetails(Arguments):
    account_id: str


@dataclass(frozen=True)
class Tool:
    arguments: type[Arguments]
    description: str
    handler: Callable


def success(data) -> dict:
    return {"status": "ok", "data": data}


def problem(status: str, message: str) -> dict:
    return {"status": status, "message": message}


def find_by(items: list[dict], field: str, value: str) -> dict | None:
    return next((item for item in items if item[field] == value), None)


def read_fixture() -> dict:
    return json.loads(DATA.joinpath("cases.json").read_text(encoding="utf-8"))


class CustomerTools:
    def __init__(self, users: dict[str, dict], user_id: str, as_of: str, kb: KnowledgeBase | None = None):
        self.user_id = user_id
        self.customer = users[user_id]
        self.as_of = as_of
        self.kb = kb
        self.tools = {
            "search_kb": Tool(Search, "Найти действующие правила банка и их источники.", self.search),
            "list_operations": Tool(Operations, "Найти операции клиента по датам и необязательной сумме в копейках.", self.operations),
            "get_cashback_status": Tool(Cashback, "Узнать персональный статус кешбэка по operation_id.", self.cashback),
            "get_cashback_categories": Tool(Categories, "Прочитать выбранные клиентом категории за YYYY-MM.", self.categories),
            "get_card_limits": Tool(CardLimits, "Проверить остаток лимита карты. cash — снятие, purchase — покупки.", self.card_limits),
            "get_savings_account_details": Tool(SavingsDetails, "Прочитать текущую ставку и состояние условий конкретного счёта.", self.savings),
        }

    def openai_tools(self) -> list[dict]:
        return [
            {"type": "function", "function": {
                "name": name, "description": tool.description,
                "parameters": tool.arguments.model_json_schema(),
            }}
            for name, tool in self.tools.items()
        ]

    def profile(self) -> dict:
        return {
            "user_id": self.user_id,
            "as_of": self.as_of,
            "cards": [{key: card[key] for key in ("card_id", "name")} for card in self.customer["cards"]],
            "accounts": [{key: account[key] for key in ("account_id", "name")} for account in self.customer["accounts"]],
        }

    def parse(self, name: str, arguments: dict) -> Arguments:
        if name not in self.tools:
            raise ValueError(f"Unknown tool: {name}")
        args = self.tools[name].arguments.model_validate(arguments)
        if args.user_id != self.user_id:
            raise PermissionError("user_id не совпадает с клиентом текущей сессии")
        return args

    def call(self, name: str, arguments: dict) -> dict:
        try:
            args = self.parse(name, arguments)
        except PermissionError as error:
            return problem("forbidden", str(error))
        except (ValueError, ValidationError) as error:
            return problem("invalid_arguments", str(error))
        if name in self.customer.get("failed_tools", []):
            return problem("unavailable", "Учебный сервис временно недоступен")
        return self.tools[name].handler(args)

    def search(self, args: Search) -> dict:
        if self.kb is None:
            raise RuntimeError("Knowledge base is required for search")
        return success(self.kb.search(args.query, self.as_of))

    def operations(self, args: Operations) -> dict:
        left, right = args.date_from.isoformat(), args.date_to.isoformat()
        return success([
            op for op in self.customer["operations"]
            if left <= op["date"] <= right
            and (args.amount_minor is None or op["amount_minor"] == args.amount_minor)
        ])

    def cashback(self, args: Cashback) -> dict:
        record = self.customer["cashback"].get(args.operation_id)
        if record is None:
            return problem("not_found", "Статус операции не найден в текущей сессии")
        return success({"operation_id": args.operation_id, **record})

    def categories(self, args: Categories) -> dict:
        return success({"month": args.month, "categories": self.customer["categories"].get(args.month, [])})

    def card_limits(self, args: CardLimits) -> dict:
        card = find_by(self.customer["cards"], "card_id", args.card_id)
        if card is None or args.kind not in card["limits"]:
            return problem("not_found", "Запрошенный лимит карты не найден")
        return success({"card_id": args.card_id, "kind": args.kind, **card["limits"][args.kind]})

    def savings(self, args: SavingsDetails) -> dict:
        account = find_by(self.customer["accounts"], "account_id", args.account_id)
        return success(account) if account else problem("not_found", "Счёт не найден в текущей сессии")
