"""Choose one next step. A decision never runs a tool."""

from dataclasses import dataclass
from decimal import Decimal

# Both model routers see these same six choices.
ROUTES = {
    "rag": "Look up a fact, rule or notice about gold or the trade in documents. "
    "This includes shop security, business licenses, workshop requirements, "
    "laboratory regulations and professional responsibilities, even when "
    "the question does not mention gold or jewelry. "
    "Choose this even if the documents might lack the answer.",
    "quote": "Look up a market rate for a specific currency, coin or gold purity "
    "in a specified market. Never use a seller's asking price as a market rate.",
    "calculate": "Calculate a value from a supplied weight and unit price.",
    "divar": "The user explicitly requests a Divar listing search with an item and city.",
    "clarify": "Ask for missing details such as gold purity, market, weight, price, "
    "city, item, draft details or what the user wants.",
    "out_of_scope": "Decline unrelated tasks, appraisals, trades, contacting sellers, "
    "revealing phone numbers, reading mail or sending mail.",
}


@dataclass(frozen=True)
class Decision:
    route: str
    reason: str
    cost_usd: Decimal | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
