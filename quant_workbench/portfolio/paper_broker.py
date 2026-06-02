from datetime import date
from math import isfinite

from quant_workbench.core.models import Order, Position, Trade


class PaperBrokerError(ValueError):
    pass


class PaperBroker:
    def __init__(
        self,
        initial_cash: float,
        commission_rate: float,
        min_commission: float,
        stamp_duty_rate: float,
        transfer_fee_rate: float,
    ):
        self.cash = float(initial_cash)
        self.positions: dict[str, Position] = {}
        self.trades: list[Trade] = []
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_duty_rate = stamp_duty_rate
        self.transfer_fee_rate = transfer_fee_rate

    def _cost(self, side: str, notional: float) -> float:
        if notional <= 0 or not isfinite(notional):
            raise PaperBrokerError("notional must be positive and finite")
        commission = max(self.min_commission, notional * self.commission_rate)
        stamp = notional * self.stamp_duty_rate if side == "sell" else 0.0
        transfer = notional * self.transfer_fee_rate
        return commission + stamp + transfer

    def execute_orders(
        self, orders: list[Order], prices: dict[str, float], trade_date: date
    ) -> list[Trade]:
        executed: list[Trade] = []
        for order in orders:
            if order.side not in {"buy", "sell"}:
                raise PaperBrokerError("order side must be buy or sell")
            if order.quantity <= 0:
                raise PaperBrokerError("order quantity must be positive")
            if order.ticker not in prices:
                raise PaperBrokerError(f"missing price for {order.ticker}")
            price = prices[order.ticker]
            if price <= 0 or not isfinite(price):
                raise PaperBrokerError("price must be positive and finite")
            notional = price * order.quantity
            cost = self._cost(order.side, notional)

            if order.side == "buy":
                total_cash_needed = notional + cost
                if total_cash_needed > self.cash:
                    continue
                self.cash -= total_cash_needed
                current = self.positions.get(order.ticker)
                if current is None:
                    self.positions[order.ticker] = Position(
                        order.ticker, order.quantity, price, price
                    )
                else:
                    new_qty = current.quantity + order.quantity
                    current.cost_basis = (
                        (current.cost_basis * current.quantity) + notional
                    ) / new_qty
                    current.quantity = new_qty
                    current.last_price = price
            else:
                current = self.positions.get(order.ticker)
                if current is None or current.quantity < order.quantity:
                    continue
                self.cash += notional - cost
                current.quantity -= order.quantity
                current.last_price = price
                if current.quantity == 0:
                    del self.positions[order.ticker]

            trade = Trade(
                order.ticker,
                order.side,
                order.quantity,
                price,
                cost,
                trade_date,
                order.reason,
            )
            self.trades.append(trade)
            executed.append(trade)
        return executed
