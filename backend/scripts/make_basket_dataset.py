"""Rebuild `data/fca_shopping_baskets.csv` from the baskets below.

Run it from the repository root:

    python3 backend/scripts/make_basket_dataset.py

Why this dataset exists
-----------------------
Market-basket data is where formal concept analysis and data mining meet.  A
transaction table is a formal context: objects are receipts, attributes are
products, and a cross means the product was on the receipt.  Under that
reading an **intent is a closed itemset**, the extent is the set of receipts
supporting it, and `|extent|` is the itemset's **support**.  The minimum
support filter in the app is then exactly the frequent-closed-itemset
problem, and the iceberg lattice is its answer.  The solar-system dataset
cannot show any of that, because its objects are planets rather than
transactions.

What the data is
----------------
Sixteen hand-written baskets over seventeen products.  **It is constructed,
not collected** -- there is no real till behind it, and the file should never
be presented as evidence about real shoppers.  It is built to the size of
`fca_solar_system.csv` (58 concepts against 60) so the two can be compared
side by side, and it is written so that a handful of facts are visible in the
diagram rather than asserted here:

* three nested chains, each one an implication between products:
  `Jam -> Butter -> Bread`, `Parmesan -> Pasta -> Pasta_sauce` and
  `Beer -> Crisps`.  Nested attributes are what put chains in a lattice, and
  they are also what In-Close reports as *absorbed* candidates, so this is
  the dataset to run the detailed stepping on.
* `Coffee` and `Tea` never share a basket, so their extents are disjoint and
  the two sit side by side as an antichain.
* the oldest anecdote in the subject, nappies with beer, is present in two
  baskets and nowhere near the top of the lattice: support 2 out of 16.  That
  is the honest version of the story, and it is why the minimum-support
  slider is worth demonstrating on this file.

Support falls off sharply, which is the point of the iceberg lattice:
58 concepts at support 1, 42 at 2, 24 at 3, 13 at 4, 5 at 5.
"""

from pathlib import Path

import pandas as pd

OUTPUT = Path(__file__).resolve().parents[2] / "data" / "fca_shopping_baskets.csv"

#: Column order, grouped the way a shop is: staples, dairy, produce, drinks,
#: the pasta shelf, the Friday-evening shelf.  The order matters a little --
#: it is the attribute order the lectic algorithms walk in.
PRODUCTS = [
    "Bread", "Butter", "Jam",
    "Milk", "Eggs", "Cheese", "Yogurt",
    "Bananas",
    "Coffee", "Tea",
    "Pasta", "Pasta_sauce", "Parmesan",
    "Beer", "Crisps", "Wine",
    "Nappies",
]

#: receipt -> the products on it.
BASKETS: dict[str, str] = {
    "Basket_01": "Bread Butter Jam Milk Coffee",
    "Basket_02": "Bread Butter Milk Eggs Coffee",
    "Basket_03": "Bread Milk Bananas Tea",
    "Basket_04": "Bread Butter Jam Tea Yogurt",
    "Basket_05": "Pasta Pasta_sauce Parmesan Wine Cheese",
    "Basket_06": "Pasta Pasta_sauce Parmesan Cheese Bread",
    "Basket_07": "Pasta Pasta_sauce Wine Bread Butter",
    "Basket_08": "Beer Crisps Nappies Bread",
    "Basket_09": "Beer Crisps Nappies Milk",
    "Basket_10": "Beer Crisps Wine",
    "Basket_11": "Nappies Milk Bananas Yogurt",
    "Basket_12": "Nappies Milk Eggs Bread",
    "Basket_13": "Cheese Wine Crisps Bread Pasta_sauce",
    "Basket_14": "Milk Eggs Yogurt Bananas Coffee",
    "Basket_15": "Coffee Milk Bread Butter Bananas",
    "Basket_16": "Tea Bread Butter Jam Eggs Yogurt",
}


def build() -> pd.DataFrame:
    unknown = {
        product
        for items in BASKETS.values()
        for product in items.split()
        if product not in PRODUCTS
    }
    if unknown:
        raise ValueError(f"basket lists a product that is not a column: {sorted(unknown)}")

    rows = {
        basket: [int(product in items.split()) for product in PRODUCTS]
        for basket, items in BASKETS.items()
    }
    frame = pd.DataFrame(rows, index=PRODUCTS).T
    frame.index.name = ""
    return frame


def main() -> None:
    frame = build()
    frame.to_csv(OUTPUT)
    print(f"wrote {OUTPUT.relative_to(Path.cwd())} ({frame.shape[0]}x{frame.shape[1]})")


if __name__ == "__main__":
    main()
