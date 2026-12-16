"""Calculate stock portfolio adjustments at the supplied market prices.

Arithmetic uses a local context with 28 significant digits. An operation that
would lose precision raises decimal.Inexact.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Context, Decimal, Inexact, InvalidOperation, Overflow, localcontext
from typing import Optional


_ZERO = Decimal(0)
_ONE = Decimal(1)
_EXACT_CONTEXT = Context(prec=28, traps=[Inexact, InvalidOperation, Overflow])
_TICKER_PATTERN = re.compile(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*")


def _normalize_ticker(ticker: str) -> str:
    """Trim and uppercase an ASCII ticker, preserving dots and hyphens."""
    if not isinstance(ticker, str):
        raise ValueError("Ticker must be a string.")
    trimmed = ticker.strip()
    if not _TICKER_PATTERN.fullmatch(trimmed):
        raise ValueError(
            f"Invalid ticker {ticker!r}. "
            "Use groups of ASCII letters or digits separated by dots or hyphens."
        )
    return trimmed.upper()


@dataclass(frozen=True)
class Stock:
    """A normalized ticker and its last available price supplied by the caller."""

    ticker: str
    last_price: Optional[Decimal] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "ticker", _normalize_ticker(self.ticker))

    def current_price(self) -> Decimal:
        """Return the supplied price or raise if it cannot be used."""
        price = self.last_price
        if not isinstance(price, Decimal) or not price.is_finite() or price <= _ZERO:
            raise ValueError(f"A finite, positive Decimal price is required for {self.ticker}.")
        return price


@dataclass(frozen=True)
class Position:
    """A long-only holding with a finite, non-negative Decimal quantity."""

    stock: Stock
    quantity: Decimal

    def __post_init__(self) -> None:
        quantity = self.quantity
        if not isinstance(quantity, Decimal) or not quantity.is_finite() or quantity < _ZERO:
            raise ValueError("Position quantity must be a finite, non-negative Decimal.")

    def market_value(self) -> Decimal:
        """Return the value of the holding at the supplied price."""
        if self.quantity == _ZERO:
            return _ZERO
        with localcontext(_EXACT_CONTEXT):
            return self.quantity * self.stock.current_price()


class Portfolio:
    """A stock-only portfolio valued in one currency, with weights that sum to one."""

    def __init__(
        self,
        positions: Iterable[Position],
        target_weights: Mapping[str, Decimal],
    ) -> None:
        self._positions = tuple(positions)
        tickers = {position.stock.ticker for position in self._positions}
        if len(tickers) != len(self._positions):
            raise ValueError("Portfolio positions must have unique tickers.")

        self._target_weights: dict[str, Decimal] = {}
        for raw_ticker, weight in target_weights.items():
            ticker = _normalize_ticker(raw_ticker)
            if ticker in self._target_weights:
                raise ValueError(f"Duplicate target ticker {ticker!r}.")
            if not isinstance(weight, Decimal) or not weight.is_finite() or weight < _ZERO:
                raise ValueError("Target weights must be finite, non-negative Decimals.")
            self._target_weights[ticker] = weight

        with localcontext(_EXACT_CONTEXT):
            if sum(self._target_weights.values(), _ZERO) != _ONE:
                raise ValueError("Target weights must sum to 1.")

    def rebalance(self) -> dict[str, Decimal]:
        """Return signed buy and sell amounts by ticker.

        Positive amounts are purchases and negative amounts are sales. The amounts
        are theoretical and can include fractions of a cent. Zero adjustments are
        omitted.
        """
        current_values = {
            position.stock.ticker: position.market_value() for position in self._positions
        }
        tickers = current_values.keys() | self._target_weights.keys()
        adjustments: dict[str, Decimal] = {}

        with localcontext(_EXACT_CONTEXT):
            total_value = sum(current_values.values(), _ZERO)
            # Target values sum to total_value, so sales fund purchases exactly.
            for ticker in sorted(tickers):
                current_value = current_values.get(ticker, _ZERO)
                target_value = total_value * self._target_weights.get(ticker, _ZERO)
                adjustment = target_value - current_value
                if adjustment != _ZERO:
                    adjustments[ticker] = adjustment

        return adjustments
