import numpy as np
import pandas as pd

from src.tierlist import count_splits, merge_variants, oos_r2, tier_of, wilson


def test_wilson_and_tiers():
    lo, hi = wilson(0.5, 100)
    assert lo < 0.5 < hi and round(hi - lo, 2) == 0.19
    assert wilson(0.0, 0) == (0.0, 0.0)
    assert [tier_of(x) for x in (3.5, 4.2, 4.5, 4.8, 5.5)] == ["S", "A", "B", "C", "D"]


def test_oos_r2_perfect_and_useless():
    placement = np.array([1, 8, 1, 8], dtype=float)
    train = np.array([True, True, False, False])
    labels = np.array([0, 1, 0, 1])
    assert oos_r2(placement, labels, train, min_n=1) == 1.0
    assert oos_r2(placement, np.zeros(4, dtype=int), train, min_n=1) <= 0


def _df(rows):
    return pd.DataFrame(rows, columns=["anchor", "units", "top4"])


def test_merge_variants_joins_same_comp_only():
    df = _df([
        ("jax", ["jax", "vi", "zeri", "ksante"], True),     # cluster 0 : version aboutie
        ("jax", ["jax", "vi", "ksante", "nasus"], True),    # cluster 1 : variante proche
        ("jinx", ["jinx", "annie", "lucian", "smeech"], True),  # cluster 2 : autre compo
    ])
    merged = merge_variants(df, np.array([0, 1, 2]), min_jaccard=0.4)
    assert merged[0] == merged[1] and merged[2] != merged[0]


def test_count_splits():
    arch = [{"carry": "a", "avg_placement": 2.5}, {"carry": "a", "avg_placement": 5.0},
            {"carry": "b", "avg_placement": 4.0}]
    assert count_splits(arch) == 1
