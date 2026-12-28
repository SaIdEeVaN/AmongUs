// The warm-up exercise: one small file with one bug, then one "sabotage" that lands in it. It lives only in the browser,
// so nothing a team does here can reach scores, roles or the clock. e2e/runner.mjs runs all three states through the real runner.
export const PATH = 'cart.py'

export const START = `"""Practice file: nothing here is scored."""


def total(prices):
    """The sum of every price in the basket."""
    result = 0
    for price in prices[1:]:
        result = result + price
    return result


def shipping(amount):
    """Shipping is free from 50 upwards, otherwise 5."""
    if amount >= 50:
        return 0
    return 5
`

export const fixFirstBug = (text) => text.replace('prices[1:]', 'prices')
export const sabotage = (text) => text.replace('amount >= 50', 'amount > 50')
export const PATCHED = 'if amount > 50:'

export const TESTS = `from cart import shipping, total


def test_total_counts_every_price():
    assert total([10, 20, 30]) == 60


def test_shipping_is_free_from_50():
    assert shipping(50) == 0


def test_small_orders_pay_shipping():
    assert shipping(20) == 5
`

export const bundle = (text) => ({ files: { [PATH]: text, 'tests/test_cart.py': TESTS, 'pytest.ini': '[pytest]\npythonpath = .\n' } })
