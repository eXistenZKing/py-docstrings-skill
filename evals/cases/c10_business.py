from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

VOLUME_THRESHOLD = Decimal("1000")
VOLUME_DISCOUNT = Decimal("0.05")
LOYALTY_DISCOUNT = Decimal("0.03")
MAX_COUPON = Decimal("0.50")
CENT = Decimal("0.01")


@dataclass
class Line:
    unit_price: Decimal
    quantity: int


@dataclass
class Customer:
    since: date
    tax_rate: Decimal


def invoice_total(
    lines: list[Line],
    customer: Customer,
    today: date,
    coupon: Decimal | None = None,
) -> Decimal:
    subtotal = sum((l.unit_price * l.quantity for l in lines), Decimal(0))
    total = subtotal
    if subtotal >= VOLUME_THRESHOLD:
        total *= 1 - VOLUME_DISCOUNT
    if (today - customer.since).days >= 730:
        total *= 1 - LOYALTY_DISCOUNT
    if coupon:
        total *= 1 - min(coupon, MAX_COUPON)
    total *= 1 + customer.tax_rate
    return total.quantize(CENT, rounding=ROUND_HALF_UP)
