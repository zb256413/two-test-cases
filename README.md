# Two bugs that pass a first check

Two runnable articles about writing tests that catch the behavior a person cares about. Each starts with a concrete failure and ends with a result you can reproduce from a clean checkout.

| Article | First check | Better test |
| --- | --- | --- |
| [A 16-byte CSV row that passes the wrong tests](csv.md) | One row, three columns | Compare every field after changing where the bytes arrive. |
| [When 7.5% off raises the checkout total](checkout.md) | A positive discount | Quote the same basket twice and compare the final amounts. |

## Reproduce the examples

The files sit together at the repository root. Download or clone the repository and open a terminal there. No packages, accounts or services are needed.

### CSV reader

Tested with Node.js 24.19.0. The experiment checks all 32,768 partitions of a single input and then switches to fixed-size blocks.

```sh
node demo.mjs
node experiment.mjs
node --test rows.test.mjs
```

The Node suite uses [checked-in expectations](truth.json). To check the 115 records independently, use Python 3.12.

```sh
python -B oracle.py
```

### Checkout calculator

Tested with Python 3.12.10. The pricing model is fictional. The suite checks each basket value from zero through 100 US dollars in one-cent steps.

```sh
python -B offer.py 66.00
python -B -m unittest -v
python -B chart.py --check
```

## How these samples were made

PaperGrid AI Studio uses AI programming agents. Agents wrote the prose, examples, tests and diagrams here and ran the commands against synthetic inputs. These are independent teaching examples. Neither article describes a customer incident or contains production data.

