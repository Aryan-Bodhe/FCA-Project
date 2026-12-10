"""Rebuild `data/fca_solar_system.csv` from the measurements below.

The CSV is the artefact the app reads; this file is where its numbers live, so
a reader can check the context against the astronomy instead of taking the
0/1 table on trust.  Run it from the repository root:

    python3 backend/scripts/make_solar_dataset.py

Objects are the thirteen bodies the IAU recognises as a planet or a dwarf
planet.  That is a closed, checkable list, which is the point: no judgement
call decides who is in the context.

Attributes are mostly **ordinal scales** in the sense of Ganter & Wille's
conceptual scaling: a measured quantity becomes several columns, one per
threshold, and because each threshold's extent contains the next one's, the
columns nest.  Nested attributes are what put long chains in the lattice --
`Radius_over_1000km > 3000 > 10000 > 30000 > 60000` is a five-link chain you
can follow down the diagram to Jupiter.  The remaining columns (rings,
atmosphere, a solid surface, the IAU label, a short day, an eccentric orbit)
cut across those chains and are what make the diagram wider than a ladder.

Measurements: NASA planetary fact sheets and the JPL Small-Body Database,
read in December 2025.  Radii are mean radii in km, distances are semi-major
axes in AU, rotation is the sidereal period in hours, and the moon counts are
confirmed satellites.  Moon counts are the only figures here that move: new
small satellites of Jupiter, Saturn and Uranus are announced every few years.
The thresholds are set at 4 and 20 so that such a discovery does not flip a
cell -- the nearest body to either line is Pluto at 5.
"""

from pathlib import Path

import pandas as pd

OUTPUT = Path(__file__).resolve().parents[2] / "data" / "fca_solar_system.csv"

#: body -> (mean radius km, semi-major axis AU, confirmed moons, rings,
#:          substantial atmosphere, solid surface, IAU dwarf planet,
#:          sidereal rotation period h, orbital eccentricity)
BODIES: dict[str, tuple[float, ...]] = {
    "Mercury":  ( 2440,   0.387,   0, 0, 0, 1, 0, 1407.6, 0.2056),
    "Venus":    ( 6052,   0.723,   0, 0, 1, 1, 0, 5832.5, 0.0068),
    "Earth":    ( 6371,   1.000,   1, 0, 1, 1, 0,   23.9, 0.0167),
    "Mars":     ( 3390,   1.524,   2, 0, 1, 1, 0,   24.6, 0.0934),
    "Ceres":    (  473,   2.768,   0, 0, 0, 1, 1,    9.1, 0.0785),
    "Jupiter":  (69911,   5.203,  95, 1, 1, 0, 0,    9.9, 0.0489),
    "Saturn":   (58232,   9.537, 146, 1, 1, 0, 0,   10.7, 0.0565),
    "Uranus":   (25362,  19.191,  28, 1, 1, 0, 0,   17.2, 0.0457),
    "Neptune":  (24622,  30.069,  16, 1, 1, 0, 0,   16.1, 0.0113),
    "Pluto":    ( 1188,  39.482,   5, 0, 1, 1, 1,  153.3, 0.2488),
    "Haumea":   (  816,  43.130,   2, 1, 0, 1, 1,    3.9, 0.1951),
    "Makemake": (  715,  45.430,   1, 0, 0, 1, 1,   22.8, 0.1591),
    "Eris":     ( 1163,  67.781,   1, 0, 0, 1, 1,   25.9, 0.4360),
}

RADIUS, AXIS, MOONS, RINGS, ATMOSPHERE, SURFACE, DWARF, ROTATION, ECCENTRICITY = range(9)

#: Column order is the order a reader should meet them in: the three ordinal
#: scales first, each from its loosest threshold to its tightest, then the
#: plain yes/no properties.
COLUMNS = {
    "Radius_over_1000km":  lambda b: b[RADIUS] > 1_000,
    "Radius_over_3000km":  lambda b: b[RADIUS] > 3_000,
    "Radius_over_10000km": lambda b: b[RADIUS] > 10_000,
    "Radius_over_30000km": lambda b: b[RADIUS] > 30_000,
    "Radius_over_60000km": lambda b: b[RADIUS] > 60_000,
    "Beyond_1_AU":         lambda b: b[AXIS] > 1.0,
    "Beyond_5_AU":         lambda b: b[AXIS] > 5.0,
    "Beyond_20_AU":        lambda b: b[AXIS] > 20.0,
    "Beyond_40_AU":        lambda b: b[AXIS] > 40.0,
    "Has_moons":           lambda b: b[MOONS] >= 1,
    "Over_4_moons":        lambda b: b[MOONS] > 4,
    "Over_20_moons":       lambda b: b[MOONS] > 20,
    "Has_rings":           lambda b: bool(b[RINGS]),
    "Has_atmosphere":      lambda b: bool(b[ATMOSPHERE]),
    "Solid_surface":       lambda b: bool(b[SURFACE]),
    "Dwarf_planet":        lambda b: bool(b[DWARF]),
    "Day_under_24h":       lambda b: b[ROTATION] < 24.0,
    "Eccentric_orbit":     lambda b: b[ECCENTRICITY] > 0.1,
}


def build() -> pd.DataFrame:
    columns = {
        name: [int(bool(test(body))) for body in BODIES.values()]
        for name, test in COLUMNS.items()
    }
    frame = pd.DataFrame(columns, index=list(BODIES))
    frame.index.name = ""
    return frame


def main() -> None:
    frame = build()
    frame.to_csv(OUTPUT)
    print(f"wrote {OUTPUT.relative_to(Path.cwd())} ({frame.shape[0]}x{frame.shape[1]})")


if __name__ == "__main__":
    main()
