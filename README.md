# Portfolio Rebalancing

Calculate how much to buy or sell to reach a target stock allocation at the supplied prices. The module uses Python 3.9+ and the standard library.

## Example

The portfolio holds 5 META shares at $100 and 4 GOOG shares at $125. The target is 40% META and 60% AAPL.

```python
from decimal import Decimal

from portfolio import Portfolio, Position, Stock

portfolio = Portfolio(
    positions=[
        Position(Stock("META", Decimal("100")), Decimal("5")),
        Position(Stock("GOOG", Decimal("125")), Decimal("4")),
    ],
    target_weights={"META": Decimal("0.40"), "AAPL": Decimal("0.60")},
)

print(portfolio.rebalance())
# {'AAPL': Decimal('600.00'), 'GOOG': Decimal('-500'), 'META': Decimal('-100.00')}
```

Sell $100 of META and the entire $500 GOOG position. Use the $600 in proceeds to buy AAPL, a new holding.

## Design decisions

- **Value-based allocation.** Target weights sum to 1 and apply to the total market value of the current holdings. Each adjustment is the target value minus the current value. An omitted target has a weight of zero.
- **Signed monetary amounts.** Positive amounts indicate purchases and negative amounts indicate sales. Returning amounts leaves share conversion and lot rounding to order execution. A new holding starts at zero value, so its purchase amount can be calculated without a quote.
- **Exact arithmetic within a limit.** `Decimal` preserves fractions of a cent. A local context with 28 significant digits raises `decimal.Inexact` if an operation would lose precision. In a successful calculation, total purchases equal total sales at the supplied prices.
- **Consistent ticker identity.** Tickers are trimmed and uppercased before matching. Duplicate positions and duplicate target entries are rejected after normalization.

## Run the tests

Run the suite from the directory containing this README.

```sh
python -m unittest -v
```

## AI assistance

[Implementation conversation with Codex (in Spanish)](conversations/implementation.md)
