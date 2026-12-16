import unittest
from decimal import Decimal, Inexact, localcontext

from portfolio import Portfolio, Position, Stock


class StockTests(unittest.TestCase):
    def test_normalizes_tickers_and_preserves_separators(self):
        for ticker, expected in (
            (" meta ", "META"),
            ("\tbrk.b\n", "BRK.B"),
            ("brk-b", "BRK-B"),
            ("abc2", "ABC2"),
        ):
            with self.subTest(ticker=ticker):
                self.assertEqual(Stock(ticker).ticker, expected)

    def test_rejects_invalid_tickers(self):
        for ticker in ("", " \t", "ME TA", "ME/TA", "BRK..B", "BRK-", "ß"):
            with self.subTest(ticker=ticker), self.assertRaises(ValueError):
                Stock(ticker)


class PositionTests(unittest.TestCase):
    def test_market_value_uses_quantity_and_last_price(self):
        stock = Stock("A", Decimal("12.34"))
        position = Position(stock, Decimal("2.5"))

        self.assertEqual(stock.current_price(), Decimal("12.34"))
        self.assertEqual(position.market_value(), Decimal("30.85"))

    def test_zero_quantity_does_not_require_a_price(self):
        position = Position(Stock("A"), Decimal("0"))

        self.assertEqual(position.market_value(), Decimal("0"))

    def test_positive_quantity_requires_a_valid_price(self):
        invalid_prices = (
            None,
            Decimal("0"),
            Decimal("-1"),
            Decimal("NaN"),
            Decimal("Infinity"),
        )
        for price in invalid_prices:
            with self.subTest(price=price), self.assertRaises(ValueError):
                Position(Stock("A", price), Decimal("1")).market_value()

    def test_rejects_negative_and_nonfinite_quantities(self):
        for quantity in (Decimal("-1"), Decimal("NaN"), Decimal("Infinity")):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                Position(Stock("A", Decimal("100")), quantity).market_value()


class PortfolioTests(unittest.TestCase):
    def test_buys_a_new_target_without_a_price(self):
        portfolio = Portfolio(
            positions=[Position(Stock("A", Decimal("100")), Decimal("10"))],
            target_weights={"A": Decimal("0.80"), "B": Decimal("0.20")},
        )

        self.assertEqual(
            portfolio.rebalance(), {"A": Decimal("-200"), "B": Decimal("200")}
        )

    def test_normalizes_target_tickers_before_matching_positions(self):
        portfolio = Portfolio(
            positions=[Position(Stock("META", Decimal("100")), Decimal("10"))],
            target_weights={"meta ": Decimal("0.80"), " brk.b ": Decimal("0.20")},
        )

        self.assertEqual(
            portfolio.rebalance(), {"META": Decimal("-200"), "BRK.B": Decimal("200")}
        )

    def test_sells_the_entire_position_when_it_has_no_target_weight(self):
        portfolio = Portfolio(
            positions=[
                Position(Stock("A", Decimal("100")), Decimal("1")),
                Position(Stock("B", Decimal("12.50")), Decimal("2")),
            ],
            target_weights={"A": Decimal("1")},
        )

        self.assertEqual(
            portfolio.rebalance(), {"A": Decimal("25"), "B": Decimal("-25")}
        )

    def test_preserves_subcent_amounts_and_balances_the_budget(self):
        portfolio = Portfolio(
            positions=[
                Position(Stock("A", Decimal("40.01")), Decimal("1")),
                Position(Stock("B", Decimal("40.01")), Decimal("1")),
            ],
            target_weights={
                "A": Decimal("0.25"),
                "B": Decimal("0.25"),
                "C": Decimal("0.50"),
            },
        )

        adjustments = portfolio.rebalance()

        self.assertEqual(
            adjustments,
            {"A": Decimal("-20.005"), "B": Decimal("-20.005"), "C": Decimal("40.01")},
        )
        self.assertEqual(sum(adjustments.values()), Decimal("0"))

    def test_already_balanced_portfolio_omits_zero_adjustments(self):
        portfolio = Portfolio(
            positions=[
                Position(Stock("A", Decimal("100")), Decimal("3")),
                Position(Stock("B", Decimal("40")), Decimal("5")),
                Position(Stock("C"), Decimal("0")),
            ],
            target_weights={"A": Decimal("0.60"), "B": Decimal("0.40")},
        )

        self.assertEqual(portfolio.rebalance(), {})

    def test_empty_portfolio_has_no_adjustments(self):
        portfolio = Portfolio(positions=[], target_weights={"A": Decimal("1")})

        self.assertEqual(portfolio.rebalance(), {})

    def test_rejects_positions_with_the_same_ticker(self):
        for ticker in ("A", " a "):
            positions = [
                Position(Stock("A", Decimal("100")), Decimal("1")),
                Position(Stock(ticker, Decimal("105")), Decimal("2")),
            ]
            with self.subTest(ticker=ticker), self.assertRaises(ValueError):
                Portfolio(positions, {"A": Decimal("1")}).rebalance()

    def test_rejects_duplicate_target_tickers_after_normalization(self):
        with self.assertRaises(ValueError):
            Portfolio([], {"META": Decimal("0.5"), " meta ": Decimal("0.5")})

    def test_rejects_invalid_target_tickers(self):
        with self.assertRaises(ValueError):
            Portfolio([], {"ME TA": Decimal("1")})

    def test_rejects_invalid_target_weights(self):
        for weights in (
            {},
            {"A": Decimal("0.80")},
            {"A": Decimal("-0.10"), "B": Decimal("1.10")},
            {"A": Decimal("NaN")},
            {"A": Decimal("Infinity")},
        ):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                Portfolio([], weights).rebalance()

    def test_calculates_exact_amounts_under_a_low_precision_context(self):
        with localcontext() as context:
            context.prec = 3
            portfolio = Portfolio(
                positions=[Position(Stock("A", Decimal("100.01")), Decimal("1.0001"))],
                target_weights={"A": Decimal("0.50"), "B": Decimal("0.50")},
            )

            self.assertEqual(
                portfolio.rebalance(),
                {"A": Decimal("-50.0100005"), "B": Decimal("50.0100005")},
            )

    def test_rejects_adjustments_that_require_more_than_28_significant_digits(self):
        price = Decimal("1.000000000000000000000000001")
        with localcontext() as context:
            context.prec = 40
            portfolio = Portfolio(
                positions=[Position(Stock("A", price), Decimal("1"))],
                target_weights={"A": Decimal("0.25"), "B": Decimal("0.75")},
            )

            with self.assertRaises(Inexact):
                portfolio.rebalance()

    def test_validates_the_exact_weight_sum_under_a_low_precision_context(self):
        with localcontext() as context:
            context.prec = 2
            weights = {"A": Decimal("0.50"), "B": Decimal("0.501")}

            with self.assertRaises(ValueError):
                Portfolio([], weights).rebalance()
