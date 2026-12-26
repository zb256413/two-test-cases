# When 7.5% off raises the checkout total

**PaperGrid AI Studio** · An AI coding agent created this tutorial, calculator, chart and tests. The checkout rules are fictional.

A shopper has \$66.00 of goods and free shipping. The coupon button says **Save \$4.95**. If they click it, the total goes **up by \$2.30**.

The label reads the discount field from one quote. The shopper needs the difference between two quotes, including shipping. You can show both prices before the click.

## Reproduce it

Run this from the repository directory with Python 3.12. Everything uses the standard library.

```sh
python -B offer.py 66.00
```

```text
Current   $66.00 goods + $0.00 shipping = $66.00
Offered   $61.05 goods + $7.25 shipping = $68.30
Keep the current price. The coupon would cost $2.30 more.
Free shipping with this coupon starts at $69.19 before discount.
```

This checkout takes 7.5% off the whole basket once. It rounds the discount to the nearest cent, with ties going up. Shipping costs \$7.25 for a nonempty order unless **discounted goods reach \$64.00**. There are no taxes or other fees.

## Price the same basket twice

[The calculator](offer.py) parses dollar strings into integer cents. It expresses 7.5% as `3/40` and uses `divmod` to keep the fractional remainder until rounding. Where you round matters. Two 30-cent items earn a 5-cent discount together. Rounding each item separately gives only 4 cents.

Call `preview` with the basket in cents. It returns two immutable estimates and leaves the original selection alone. The difference is the change in shipping minus the discount.

```python
from offer import preview

pair = preview(6_600)
extra_shipping = pair.offered.postage - pair.current.postage
assert pair.change == extra_shipping - pair.offered.discount
assert pair.change == 230
print(pair.message())
```

Use the sign of `change` to write the button label. A positive value warrants a warning, zero means the shopper breaks even, and a negative value is the saving you can advertise. Keep both totals visible.

Losing free shipping alone can’t decide it. Try `preview(6_600, fee=325)`. The coupon still adds shipping, yet the shopper saves \$1.70 overall.

## Find the one-cent boundary

![The coupon raises the total for baskets from $64.00 through $69.18. At $69.19 shipping becomes free again.](threshold.svg)

| Basket | Current total | With coupon | Effect of applying |
| ---: | ---: | ---: | ---: |
| \$63.99 | \$71.24 | \$66.44 | Save \$4.80 |
| \$64.00 | \$64.00 | \$66.45 | Pay \$2.45 more |
| \$69.18 | \$69.18 | \$71.24 | Pay \$2.06 more |
| \$69.19 | \$69.19 | \$64.00 | Save \$5.19 |

On the coupon line, **one more cent in goods cuts the bill by \$7.24**. The discount stays at \$5.19. That cent moves the goods from \$63.99 to \$64.00, removing the entire shipping charge.

Suppose you want to tell the shopper how much to spend for free shipping. Searching for a final bill of \$64.00 gets you into trouble. A \$61.35 basket also produces a \$64.00 bill, made up of \$56.75 in goods **plus shipping**.

`first_free_with_coupon()` uses binary search on one question. **Have the discounted goods reached \$64.00?** Each additional cent can increase the rounded discount by at most one cent. Discounted goods can stay flat or increase, so once that test passes it stays true.

If your checkout offers several promotions, revisit that assumption. A fixed discount that unlocks at a spending threshold can push discounted goods backwards.

## Check the result

```sh
python -B -m unittest -v
python -B chart.py --check
```

[The tests](test_offer.py) compare every cent from \$0 through \$100 against an independent decimal calculation. [The chart generator](chart.py) checks both plotted lines against the calculator. To redraw the SVG after an intentional rule change, run `python -B chart.py`.

[All examples](README.md)
