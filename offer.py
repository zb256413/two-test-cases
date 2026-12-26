"""Compare two fictional checkout totals. Monetary values are integer US cents."""

from dataclasses import dataclass
import argparse
import re

FREE_AT = 6_400
POSTAGE = 725
COUPON = (3, 40)  # 7.5% exactly


def require_cents(value: int) -> None:
    if type(value) is not int:  # bool is a subclass of int
        raise TypeError("Expected whole cents")
    if value < 0:
        raise ValueError("Expected a nonnegative amount")


def saving(cents: int) -> int:
    """Apply the coupon once to the basket. Round a half cent up."""
    require_cents(cents)
    numerator, denominator = COUPON
    whole, remainder = divmod(cents * numerator, denominator)
    return whole + int(2 * remainder >= denominator)


@dataclass(frozen=True)
class Estimate:
    subtotal: int
    discount: int
    postage: int

    @property
    def goods(self) -> int:
        return self.subtotal - self.discount

    @property
    def due(self) -> int:
        return self.goods + self.postage


def estimate(subtotal: int, *, use_coupon: bool, fee: int = POSTAGE) -> Estimate:
    require_cents(subtotal)
    require_cents(fee)
    if type(use_coupon) is not bool:
        raise TypeError("use_coupon must be True or False")
    discount = saving(subtotal) if use_coupon else 0
    charge = fee if 0 < subtotal - discount < FREE_AT else 0
    return Estimate(subtotal, discount, charge)


@dataclass(frozen=True)
class Preview:
    current: Estimate
    offered: Estimate

    @property
    def change(self) -> int:
        """Positive means applying the coupon costs more."""
        return self.offered.due - self.current.due

    def message(self) -> str:
        if self.change > 0:
            return f"Keep the current price. The coupon would cost {usd(self.change)} more."
        if self.change < 0:
            return f"Apply the coupon to save {usd(-self.change)} including shipping."
        return "The coupon leaves the total unchanged."


def preview(subtotal: int, *, fee: int = POSTAGE) -> Preview:
    """Quote the same basket twice without changing the shopper's selection."""
    return Preview(
        estimate(subtotal, use_coupon=False, fee=fee),
        estimate(subtotal, use_coupon=True, fee=fee),
    )


def first_free_with_coupon() -> int:
    """Find the first subtotal whose discounted goods qualify for free shipping."""
    def qualifies(cents: int) -> bool:
        return cents - saving(cents) >= FREE_AT

    low, high = 0, FREE_AT
    while not qualifies(high):
        high *= 2
    # Invariant: low fails, high qualifies, and eligibility never reverses.
    while high - low > 1:
        middle = (low + high) // 2
        if qualifies(middle):
            high = middle
        else:
            low = middle
    return high


def usd(cents: int) -> str:
    require_cents(cents)
    dollars, pennies = divmod(cents, 100)
    return f"${dollars}.{pennies:02d}"


def parse_usd(text: str) -> int:
    match = re.fullmatch(r"([0-9]+)(?:\.([0-9]{1,2}))?", text)
    if not match:
        raise ValueError("Use dollars and at most two decimal places")
    dollars, fraction = match.groups()
    return int(dollars) * 100 + int((fraction or "").ljust(2, "0"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("basket", type=parse_usd, help="USD before the coupon, e.g. 66.00")
    args = parser.parse_args()
    check = preview(args.basket)
    for label, bill in [("Current", check.current), ("Offered", check.offered)]:
        print(f"{label}   {usd(bill.goods)} goods + {usd(bill.postage)} shipping = {usd(bill.due)}")
    print(check.message())
    print(f"Free shipping with this coupon starts at {usd(first_free_with_coupon())} before discount.")


if __name__ == "__main__":
    main()
