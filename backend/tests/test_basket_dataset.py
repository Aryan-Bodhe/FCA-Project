"""What `data/fca_shopping_baskets.csv` promises.

Like the solar-system dataset, this one is built rather than collected, so
the file and the intent behind it can drift apart.  These tests pin the three
things it exists for: that the table still follows from the baskets, that the
product implications it was built around still hold (they are what puts
chains in the lattice and what In-Close reports as absorbed candidates), and
that intents really are closed itemsets with the support profile the
minimum-support demo relies on.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

from algorithms import NextClosure
from helpers import DATA_DIR, load_context
from tracing.context_tools import validate_frame

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_basket_dataset import BASKETS, PRODUCTS, build  # noqa: E402

DATASET = "fca_shopping_baskets"

#: Each chain, rarest product first. Every extent must sit strictly inside
#: the next, which is the same as saying the left product implies the right.
CHAINS = [
    ["Jam", "Butter", "Bread"],
    ["Parmesan", "Pasta", "Pasta_sauce"],
    ["Beer", "Crisps"],
]


@pytest.fixture(scope="module")
def frame() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / f"{DATASET}.csv", index_col=0)


@pytest.fixture(scope="module")
def concepts():
    return [
        (frozenset(c.objects), frozenset(c.attributes))
        for c in NextClosure(load_context(DATASET)).run()
    ]


def support(concepts, product: str) -> frozenset:
    """The baskets containing `product`: the extent of its own concept."""
    return max((extent for extent, intent in concepts if product in intent), key=len)


# ------------------------------------------------------- the table vs the data


def test_csv_still_follows_from_the_baskets():
    """Editing the CSV by hand, or the baskets without rebuilding, fails here."""
    assert (DATA_DIR / f"{DATASET}.csv").read_text() == build().to_csv()


def test_it_is_sixteen_baskets_over_seventeen_products(frame):
    assert list(frame.index) == list(BASKETS)
    assert list(frame.columns) == PRODUCTS
    assert frame.shape == (16, 17)


def test_it_passes_the_same_gate_as_an_upload(frame):
    validate_frame(frame)


def test_no_two_baskets_and_no_two_products_are_indistinguishable(frame):
    """Duplicates collapse into one node and waste a row or a column of a
    dataset whose whole job is to be legible."""
    assert not frame.duplicated().any(), list(frame[frame.duplicated(keep=False)].index)
    assert not frame.T.duplicated().any(), list(frame.T[frame.T.duplicated(keep=False)].index)


# --------------------------------------------------------------- the structure


@pytest.mark.parametrize("chain", CHAINS, ids=["jam", "parmesan", "beer"])
def test_the_product_chains_nest_strictly(concepts, chain):
    for rarer, commoner in zip(chain, chain[1:], strict=False):
        assert support(concepts, rarer) < support(concepts, commoner), (
            f"every basket with {rarer} should also have {commoner}"
        )


def test_coffee_and_tea_never_share_a_basket(concepts):
    """Disjoint extents, so the two sit side by side rather than in a chain:
    a nominal scale in the middle of an otherwise chained lattice."""
    assert not (support(concepts, "Coffee") & support(concepts, "Tea"))


def test_the_lattice_is_the_size_of_the_solar_one(concepts):
    """58 against the solar system's 60, so the two are comparable in class."""
    assert len(concepts) == 58


# ------------------------------------------------- intents are closed itemsets


def test_every_intent_is_a_closed_itemset(frame, concepts):
    """The claim the dataset is here to make. For each concept, the intent is
    every product on all of its baskets, so no further product can be added
    without losing a basket. Checked against the table, not the algorithm."""
    for extent, intent in concepts:
        if not extent:
            continue
        rows = frame.loc[sorted(extent)]
        shared = {str(p) for p in rows.columns[rows.all(axis=0)]}
        assert shared == set(intent)
        for product in set(PRODUCTS) - shared:
            bigger = rows.index[rows[product] == 1]
            assert len(bigger) < len(extent)


def test_support_falls_off_the_way_the_iceberg_demo_needs(concepts):
    """The minimum-support slider is only worth showing if the lattice
    actually shrinks. These are the counts behind that claim."""
    counts = {k: sum(1 for extent, _ in concepts if len(extent) >= k) for k in range(1, 6)}
    # 57 rather than 58 at support 1: the bottom concept has an empty extent,
    # since no basket holds all seventeen products.
    assert counts == {1: 57, 2: 42, 3: 24, 4: 13, 5: 5}


def test_the_frequent_closed_itemsets_are_the_ones_a_shop_would_expect(concepts):
    """Support 3 and above, which is where the slider lands in the demo."""
    frequent = {tuple(sorted(intent)) for extent, intent in concepts if len(extent) >= 3}
    assert ("Bread", "Butter") in frequent
    assert ("Bread", "Butter", "Jam") in frequent
    assert ("Beer", "Crisps") in frequent
    assert ("Pasta", "Pasta_sauce") in frequent


def test_nappies_and_beer_is_a_real_but_rare_pattern(concepts):
    """The anecdote the subject is famous for, at its honest size: two
    baskets out of sixteen, and a concept rather than a coincidence."""
    both = support(concepts, "Beer") & support(concepts, "Nappies")
    assert both == frozenset({"Basket_08", "Basket_09"})
    intent = next(i for extent, i in concepts if extent == both)
    assert set(intent) == {"Beer", "Crisps", "Nappies"}
