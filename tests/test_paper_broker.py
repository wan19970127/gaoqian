from datetime import date
from math import inf, nan

import pytest

from quant_workbench.core.models import Order
from quant_workbench.portfolio.paper_broker import PaperBroker, PaperBrokerError


def make_broker(initial_cash=100000):
    return PaperBroker(
        initial_cash=initial_cash,
        commission_rate=0.0003,
        min_commission=5,
        stamp_duty_rate=0.0005,
        transfer_fee_rate=0.00001,
    )


def test_paper_broker_executes_buy_and_updates_exact_cash():
    broker = make_broker(
        initial_cash=100000,
    )
    order = Order("000001.SZ", "buy", 1000, 10.0, "test buy")

    trades = broker.execute_orders([order], {"000001.SZ": 10.0}, date(2026, 6, 1))

    assert len(trades) == 1
    assert trades[0].cost == 5.1
    assert broker.positions["000001.SZ"].quantity == 1000
    assert broker.cash == pytest.approx(89994.9)


def test_paper_broker_executes_sell_and_updates_exact_cash():
    broker = make_broker()
    broker.execute_orders(
        [Order("000001.SZ", "buy", 1000, 10.0, "buy")],
        {"000001.SZ": 10.0},
        date(2026, 6, 1),
    )

    trades = broker.execute_orders(
        [Order("000001.SZ", "sell", 400, 12.0, "sell")],
        {"000001.SZ": 12.0},
        date(2026, 6, 2),
    )

    assert len(trades) == 1
    assert trades[0].cost == pytest.approx(7.448)
    assert broker.cash == pytest.approx(94787.452)
    assert broker.positions["000001.SZ"].quantity == 600


def test_paper_broker_skips_buy_when_cash_is_insufficient():
    broker = make_broker(initial_cash=1000)

    trades = broker.execute_orders(
        [Order("000001.SZ", "buy", 1000, 10.0, "too expensive")],
        {"000001.SZ": 10.0},
        date(2026, 6, 1),
    )

    assert trades == []
    assert broker.cash == 1000
    assert broker.positions == {}


def test_paper_broker_skips_sell_when_position_is_insufficient():
    broker = make_broker()

    trades = broker.execute_orders(
        [Order("000001.SZ", "sell", 1, 10.0, "no shares")],
        {"000001.SZ": 10.0},
        date(2026, 6, 1),
    )

    assert trades == []
    assert broker.cash == 100000
    assert broker.positions == {}


def test_paper_broker_averages_cost_after_multiple_buys():
    broker = make_broker()

    broker.execute_orders(
        [Order("000001.SZ", "buy", 1000, 10.0, "first buy")],
        {"000001.SZ": 10.0},
        date(2026, 6, 1),
    )
    broker.execute_orders(
        [Order("000001.SZ", "buy", 500, 16.0, "second buy")],
        {"000001.SZ": 16.0},
        date(2026, 6, 2),
    )

    position = broker.positions["000001.SZ"]
    assert position.quantity == 1500
    assert position.cost_basis == pytest.approx(12.0)
    assert position.last_price == 16.0


def test_paper_broker_deletes_position_after_full_liquidation():
    broker = make_broker()
    broker.execute_orders(
        [Order("000001.SZ", "buy", 1000, 10.0, "buy")],
        {"000001.SZ": 10.0},
        date(2026, 6, 1),
    )

    broker.execute_orders(
        [Order("000001.SZ", "sell", 1000, 10.0, "sell all")],
        {"000001.SZ": 10.0},
        date(2026, 6, 2),
    )

    assert "000001.SZ" not in broker.positions


def test_paper_broker_rejects_invalid_side():
    broker = make_broker()
    order = Order("000001.SZ", "hold", 1000, 10.0, "bad side")

    with pytest.raises(PaperBrokerError):
        broker.execute_orders([order], {"000001.SZ": 10.0}, date(2026, 6, 1))


@pytest.mark.parametrize("quantity", [0, -1])
def test_paper_broker_rejects_nonpositive_quantity(quantity):
    broker = make_broker()
    order = Order("000001.SZ", "buy", quantity, 10.0, "bad quantity")

    with pytest.raises(PaperBrokerError):
        broker.execute_orders([order], {"000001.SZ": 10.0}, date(2026, 6, 1))


@pytest.mark.parametrize("price", [0, -1, inf, -inf, nan])
def test_paper_broker_rejects_nonpositive_or_nonfinite_price(price):
    broker = make_broker()
    order = Order("000001.SZ", "buy", 1000, 10.0, "bad price")

    with pytest.raises(PaperBrokerError):
        broker.execute_orders([order], {"000001.SZ": price}, date(2026, 6, 1))


def test_paper_broker_rejects_missing_price():
    broker = make_broker()
    order = Order("000001.SZ", "buy", 1000, 10.0, "missing price")

    with pytest.raises(PaperBrokerError):
        broker.execute_orders([order], {}, date(2026, 6, 1))
