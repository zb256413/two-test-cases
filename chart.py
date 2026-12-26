"""Draw the two totals directly from the example calculator, one point per cent."""

from pathlib import Path
import argparse

from offer import FREE_AT, first_free_with_coupon, preview, usd

OUTPUT = Path(__file__).with_name("threshold.svg")
LEFT, RIGHT = 6_000, 7_400
BOTTOM, TOP = 6_200, 7_400


def render() -> str:
    # Convert cents to screen coordinates only after all invoices have been priced.
    def x(cents: int) -> float:
        return 78 + (cents - LEFT) * 840 / (RIGHT - LEFT)

    def y(cents: int) -> float:
        return 439 - (cents - BOTTOM) * 318 / (TOP - BOTTOM)

    regular, coupon = [], []
    for cents in range(LEFT, RIGHT + 1):
        pair = preview(cents)
        regular.append(f"{x(cents):.1f},{y(pair.current.due):.1f}")
        coupon.append(f"{x(cents):.1f},{y(pair.offered.due):.1f}")

    edge = first_free_with_coupon()
    last = preview(edge - 1).offered.due
    first = preview(edge).offered.due
    a, b = x(FREE_AT), x(edge)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 548" width="960" height="548" '
        'role="img" aria-labelledby="chart-title chart-desc">',
        '<title id="chart-title">Checkout total with and without a coupon</title>',
        f'<desc id="chart-desc">The coupon raises the total from {usd(FREE_AT)} through '
        f'{usd(edge-1)} in goods. On the coupon line, a one-cent increase in goods '
        f'lowers the total from {usd(last)} to {usd(first)} at {usd(edge)}.</desc>',
        '<rect width="960" height="548" rx="14" fill="#f8f9fc"/>',
        '<g font-family="Arial, Helvetica, sans-serif" font-size="19" fill="#222132">',
        '<text x="35" y="49" font-size="28" font-weight="bold">Total due (USD)</text>',
        '<path d="M453 42h46" fill="none" stroke="#006957" stroke-width="4"/>',
        '<text x="510" y="49">Current</text>',
        '<path d="M651 42h46" stroke="#733a9f" stroke-width="4" stroke-dasharray="10 5"/>',
        '<text x="710" y="49">With 7.5% coupon</text>',
        f'<rect x="{a}" y="75" width="{b-a:.1f}" height="364" fill="#ffedbf"/>',
        f'<text x="{(a+b)/2:.1f}" y="100" text-anchor="middle" font-weight="bold" '
        'fill="#784714">Coupon costs more</text>',
    ]
    for amount in range(BOTTOM, TOP + 1, 200):
        svg.extend([
            f'<path d="M78 {y(amount)}H918" stroke="#c7ccd7"/>',
            f'<text x="65" y="{y(amount)+6}" text-anchor="end">{usd(amount).removesuffix(".00")}</text>',
        ])
    for amount in [LEFT, FREE_AT, 6_600, edge, 7_200, RIGHT]:
        label = usd(amount).removesuffix(".00")
        svg.extend([
            f'<path d="M{x(amount):.1f} 439v8" stroke="#535665"/>',
            f'<text x="{x(amount):.1f}" y="472" text-anchor="middle">{label}</text>',
        ])
    svg.extend([
        '<polyline id="current" stroke="#006957" stroke-width="4" stroke-linejoin="round" '
        f'fill="none" points="{" ".join(regular)}"/>',
        '<polyline id="coupon" stroke="#733a9f" stroke-width="4" stroke-linejoin="round" '
        f'stroke-dasharray="10 5" fill="none" points="{" ".join(coupon)}"/>',
        '<g fill="#57267f" font-weight="bold">',
        f'<circle cx="{x(edge-1):.1f}" cy="{y(last):.1f}" r="6"/>',
        f'<circle cx="{b:.1f}" cy="{y(first):.1f}" r="6"/>',
        f'<text x="{b-14:.1f}" y="{y(last)-23:.1f}" text-anchor="end">{usd(edge-1)} → {usd(last)}</text>',
        f'<text x="{b+14:.1f}" y="{y(first)+26:.1f}">{usd(edge)} → {usd(first)}</text>',
        '</g>',
        '<text x="498" y="521" text-anchor="middle" font-size="21">Basket before discount (USD)</text>',
        '</g></svg>',
    ])
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the included file without writing it")
    if parser.parse_args().check:
        if OUTPUT.read_text(encoding="utf-8") != render():
            raise SystemExit("Chart differs. Run python -B chart.py to rebuild.")
        print("Chart matches both series.")
    else:
        OUTPUT.write_bytes(render().encode("utf-8"))
