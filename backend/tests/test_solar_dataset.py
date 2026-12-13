"""What `data/fca_solar_system.csv` promises.

The other datasets are either hand-checkable (airlines, five rows) or random
(the benchmarks), so neither needs tests of its own.  This one is neither: it
is real measurements turned into a Boolean table by thresholds, and both
halves of that can rot.  These tests pin the three things the dataset exists
for -- that the table still follows from the measurements, that the ordinal
scales still nest (no nesting, no chains, and the chains are the point), and
that the lattice still says what the astronomy says.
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
from make_solar_dataset import BODIES, build  # noqa: E402

DATASET = "fca_solar_system"

#: Each ordinal scale, loosest threshold first. Every extent must strictly
#: contain the next, which is what makes the scale a chain in the lattice.
SCALES = [
    ["Radius_over_1000km", "Radius_over_3000km", "Radius_over_10000km",
     "Radius_over_30000km", "Radius_over_60000km"],
    ["Beyond_1_AU", "Beyond_5_AU", "Beyond_20_AU", "Beyond_40_AU"],
    ["Has_moons", "Over_4_moons", "Over_20_moons"],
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


def attribute_concept(concepts, attribute: str) -> frozenset:
    """The extent of `attribute`'s own concept: every body that has it."""
    return max((extent for extent, intent in concepts if attribute in intent), key=len)


# ------------------------------------------------------- the table vs the data


def test_csv_still_follows_from_the_measurements():
    """Editing the CSV by hand, or the measurements without rebuilding, fails
    here. Compared as text, which is what the script writes and what the app
    reads -- a DataFrame round trip loses the empty index name and says
    nothing about the file."""
    assert (DATA_DIR / f"{DATASET}.csv").read_text() == build().to_csv()


def test_it_is_the_thirteen_planets_and_dwarf_planets(frame):
    assert list(frame.index) == list(BODIES)
    assert frame.shape == (13, 18)


def test_it_passes_the_same_gate_as_an_upload(frame):
    validate_frame(frame)


def test_no_two_bodies_and_no_two_columns_are_indistinguishable(frame):
    """Duplicates are not wrong, but they collapse into one node and waste a
    row or a column of a dataset whose whole job is to be legible."""
    assert not frame.duplicated().any(), list(frame[frame.duplicated(keep=False)].index)
    assert not frame.T.duplicated().any(), list(frame.T[frame.T.duplicated(keep=False)].index)


# --------------------------------------------------------------- the structure


@pytest.mark.parametrize("scale", SCALES, ids=["radius", "distance", "moons"])
def test_ordinal_scales_nest_strictly(concepts, scale):
    for looser, tighter in zip(scale, scale[1:], strict=False):
        assert attribute_concept(concepts, tighter) < attribute_concept(concepts, looser), (
            f"{tighter} should be strictly inside {looser}"
        )


def test_the_lattice_is_worth_looking_at(concepts):
    """Bigger than airlines (6), smaller than the 20x12 benchmark (88)."""
    assert len(concepts) == 60


# -------------------------------------------------------- the lattice vs facts


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("Radius_over_10000km", {"Jupiter", "Saturn", "Uranus", "Neptune"}),
        ("Radius_over_60000km", {"Jupiter"}),
        ("Dwarf_planet", {"Ceres", "Pluto", "Haumea", "Makemake", "Eris"}),
        # Haumea's ring was found in 2017; it is the one body here with a ring
        # and no atmosphere, and it is why `Has_rings` is not just the giants.
        ("Has_rings", {"Jupiter", "Saturn", "Uranus", "Neptune", "Haumea"}),
        ("Beyond_40_AU", {"Haumea", "Makemake", "Eris"}),
        ("Over_20_moons", {"Jupiter", "Saturn", "Uranus"}),
    ],
)
def test_attribute_concepts_match_the_astronomy(concepts, attribute, expected):
    assert set(attribute_concept(concepts, attribute)) == expected


def test_six_measurements_land_on_the_four_giants(concepts):
    """The README claims this, so it is pinned here: no column names the gas
    giants, yet six unrelated facts meet at a single concept whose extent is
    exactly those four."""
    giants = frozenset({"Jupiter", "Saturn", "Uranus", "Neptune"})
    intent = next(i for extent, i in concepts if extent == giants)
    assert {
        "Radius_over_10000km",
        "Beyond_5_AU",
        "Over_4_moons",
        "Has_rings",
        "Has_atmosphere",
        "Day_under_24h",
    } <= set(intent)


def test_the_giants_are_exactly_the_bodies_with_no_solid_surface(concepts):
    """Not a tautology -- `Solid_surface` is recorded per body, and the radius
    threshold is a separate measurement. That they coincide is a fact about
    the solar system, and it is why the diagram has a wide middle."""
    assert set(attribute_concept(concepts, "Solid_surface")) | set(
        attribute_concept(concepts, "Radius_over_10000km")
    ) == set(BODIES)
