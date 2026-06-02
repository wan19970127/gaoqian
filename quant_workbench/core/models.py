from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal


Market = Literal["CN", "HK_CONNECT"]
Stage = Literal["watch", "start", "accelerate", "divergence", "fade"]
DecisionHint = Literal["buy", "hold", "reduce", "avoid"]
OrderSide = Literal["buy", "sell"]


@dataclass(frozen=True)
class StockInfo:
    ticker: str
    name: str
    market: Market
    list_date: date
    is_st: bool
    exchange: str


@dataclass(frozen=True)
class AIReport:
    ticker: str
    as_of_date: date
    sentiment_heat_score: float
    fact_confirmation_score: float
    catalyst_score: float
    risk_event_score: float
    bull_bear_balance_score: float
    confidence: float
    stage: Stage
    decision_hint: DecisionHint
    key_reasons: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class Order:
    ticker: str
    side: OrderSide
    quantity: int
    planned_price: float
    reason: str


@dataclass(frozen=True)
class Trade:
    ticker: str
    side: OrderSide
    quantity: int
    price: float
    cost: float
    trade_date: date
    reason: str


@dataclass
class Position:
    ticker: str
    quantity: int
    cost_basis: float
    last_price: float

    @property
    def market_value(self) -> float:
        return self.quantity * self.last_price
