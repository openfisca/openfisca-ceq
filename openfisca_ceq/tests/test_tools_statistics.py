"""Garde-fous de ``openfisca_ceq.tools.statistics`` : égalité aux calculs actuels.

Les références sont soit appelées directement (``openfisca_survey_manager``), soit des
copies gelées du code des dépôts pays (on ne peut pas dépendre d'eux ici) :

- ``ref_weighted_gini`` et ``ref_deciles_tunisie`` : copie de
  ``ceq_tunisie/survey_scenario/compute_ceq_statistics.py`` (ceq-tunisie, main 0f61700) ;
- ``ref_pivot_sum`` : agrégation de ``compute_pivot_table(aggfunc="sum")`` de
  openfisca-survey-manager 6.7 (valeur multipliée par le poids, somme par groupe), utilisée
  par ``incidence_table`` et ``concentration_share`` d'openfisca-ceq-afrique-ouest, sans
  leurs arrondis ;
- ``ref_decile_formula`` : corps de ``compute_decile_income_per_capita``
  (``openfisca_ceq/variables/statistics.py``).

Tolérance : écart relatif 1e-12 (bruit d'ordre de sommation). Les jeux sont tirés avec
des graines fixes et comportent des ex aequo, des zéros, des revenus négatifs et des
ménages vides.
"""

import numpy as np
import pandas as pd
import pytest
from openfisca_survey_manager.policy import statshelpers

from openfisca_ceq.tools import statistics as st

RTOL = 1e-12


# --- Références gelées ------------------------------------------------------------------


def ref_weighted_gini(x, w):
    o = np.argsort(x, kind="mergesort")
    x, w = x[o], w[o]
    cx = np.cumsum(x * w)
    if cx[-1] == 0:
        return np.nan
    cx0 = np.concatenate([[0.0], cx[:-1]])
    return float(1.0 - (w * (cx + cx0)).sum() / (w.sum() * cx[-1]))


def ref_summary_tunisie(y, nppl, hw, povline):
    y_pc = np.divide(y, nppl, out=np.zeros_like(y), where=nppl > 0)
    person_w = hw * nppl
    mean_pc = float((y_pc * person_w).sum() / person_w.sum())
    poor = (y_pc < povline).astype(float)
    headcount = float((poor * person_w).sum() / person_w.sum())
    return mean_pc, ref_weighted_gini(y_pc, person_w), headcount


def ref_deciles_tunisie(dec, y_pc, person_w):
    df = pd.DataFrame({"decile": dec, "y_pc": y_pc, "w": person_w})
    return df.groupby("decile").apply(
        lambda d: pd.Series(
            {
                "mean_pc_dt": float((d.y_pc * d.w).sum() / d.w.sum()),
                "pop_share_pct": float(100.0 * d.w.sum() / person_w.sum()),
            }
        ),
        include_groups=False,
    )


def ref_decile_formula(income, nppl, hw):
    weights = hw * nppl
    return statshelpers.mark_weighted_percentiles(
        income / nppl, np.arange(1, 11), weights, method=2
    )


def ref_pivot_sum(values: dict, groups, weights):
    frame = pd.DataFrame({k: v * weights for k, v in values.items()})
    frame["group"] = groups
    return frame.pivot_table(index="group", values=list(values), aggfunc="sum")


# --- Jeux de données --------------------------------------------------------------------


def household_sample(seed, n):
    rng = np.random.default_rng(seed)
    nppl = rng.integers(1, 9, n).astype(float)
    hw = rng.uniform(50.0, 400.0, n)
    income = rng.lognormal(8.0, 1.0, n) * nppl
    income[rng.random(n) < 0.05] = 0.0
    income[rng.random(n) < 0.02] *= -0.1
    income[: n // 20] = income[n // 20 : 2 * (n // 20)]  # ex aequo
    hw[: n // 50] = hw[n // 50 : 2 * (n // 50)]
    tax = np.maximum(income, 0.0) * rng.uniform(0.0, 0.3, n)
    povline = np.full(n, float(np.median(income / nppl)))
    return income, nppl, hw, tax, povline


SAMPLES = [(seed, n) for seed in (0, 1, 2) for n in (11, 97, 1000, 5003)]


def assert_close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=RTOL, atol=0.0)


# --- Tests --------------------------------------------------------------------------------


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_summary_equals_tunisie(seed, n):
    income, nppl, hw, _, povline = household_sample(seed, n)
    mean_pc, gini_ref, headcount_ref = ref_summary_tunisie(income, nppl, hw, povline)
    y_pc = st.per_capita(income, nppl)
    weights = st.person_weights(hw, nppl)
    assert_close(st.weighted_mean(y_pc, weights), mean_pc)
    assert_close(st.gini(y_pc, weights), gini_ref)
    assert_close(st.headcount(y_pc, povline, weights), headcount_ref)


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_gini_equals_survey_manager(seed, n):
    income, nppl, hw, _, _ = household_sample(seed, n)
    y_pc, weights = income / nppl, hw * nppl
    assert_close(st.gini(y_pc, weights), statshelpers.gini(y_pc, weights))
    assert_close(st.gini(y_pc), statshelpers.gini(y_pc))
    assert_close(
        st.gini(pd.Series(y_pc), pd.Series(weights)), statshelpers.gini(y_pc, weights)
    )


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_shares_equal_survey_manager(seed, n):
    income, nppl, hw, _, _ = household_sample(seed, n)
    y_pc, weights = income / nppl, hw * nppl
    assert st.bottom_share(y_pc, 0.4, weights) == statshelpers.bottom_share(
        y_pc, 0.4, weights=weights
    )
    assert st.top_share(y_pc, 0.1, weights) == statshelpers.top_share(
        y_pc, 0.1, weights=weights
    )
    table = st.inequality_table({"a": y_pc, "b": np.abs(y_pc)}, weights)
    assert list(table.index) == ["Gini", "Bottom 40 %", "Top 10 %"]
    assert_close(table.loc["Gini", "b"], statshelpers.gini(np.abs(y_pc), weights))


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_decile_labels_equal_variable_formula(seed, n):
    income, nppl, hw, _, _ = household_sample(seed, n)
    labels = st.decile_labels(income / nppl, hw * nppl)
    np.testing.assert_array_equal(labels, ref_decile_formula(income, nppl, hw))
    assert labels.min() >= 1 and labels.max() <= 10


def test_decile_labels_below_ten_observations():
    labels = st.decile_labels([1.0, 2.0, 3.0], [1.0, 1.0, 1.0])
    np.testing.assert_array_equal(labels, [0, 0, 0])


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_decile_table_equals_tunisie(seed, n):
    income, nppl, hw, _, _ = household_sample(seed, n)
    y_pc, weights = st.per_capita(income, nppl), st.person_weights(hw, nppl)
    dec = st.decile_labels(y_pc, weights)
    expected = ref_deciles_tunisie(dec, y_pc, weights)
    table = st.decile_table(y_pc, dec, weights)
    np.testing.assert_array_equal(table.index.to_numpy(), expected.index.to_numpy())
    assert_close(table["mean"].to_numpy(), expected["mean_pc_dt"].to_numpy())
    assert_close(
        table["population_share_pct"].to_numpy(), expected["pop_share_pct"].to_numpy()
    )


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_incidence_and_concentration_equal_pivot(seed, n):
    income, nppl, hw, tax, _ = household_sample(seed, n)
    dec = st.decile_labels(income / nppl, hw * nppl)
    pivot = ref_pivot_sum({"tax": tax, "income": income}, dec, hw)
    incidence = st.incidence_by_group(tax, income, dec, hw)
    assert_close(incidence.to_numpy(), (pivot["tax"] / pivot["income"]).to_numpy())
    shares = st.concentration_shares(tax, dec, hw)
    assert_close(shares.to_numpy(), (pivot["tax"] / pivot["tax"].sum()).to_numpy())
    assert_close(shares.sum(), 1.0)
    unweighted = st.concentration_shares(tax, dec)
    pivot_unweighted = ref_pivot_sum({"tax": tax}, dec, np.ones(n))["tax"]
    assert_close(
        unweighted.to_numpy(), (pivot_unweighted / pivot_unweighted.sum()).to_numpy()
    )


@pytest.mark.parametrize(("seed", "n"), SAMPLES)
def test_concentration_coefficient_properties(seed, n):
    income, nppl, hw, tax, _ = household_sample(seed, n)
    y_pc, weights = income / nppl, hw * nppl
    # Classé par lui-même : le coefficient de concentration est le Gini.
    assert_close(
        st.concentration_coefficient(y_pc, y_pc, weights), st.gini(y_pc, weights)
    )
    # Un transfert forfaitaire par tête a un coefficient nul.
    assert abs(st.concentration_coefficient(np.ones(n), y_pc, weights)) < 1e-12
    # Classement inversé d'un revenu strictement croissant : opposé du Gini.
    positive = np.sort(np.abs(y_pc) + 1.0)
    assert_close(
        st.concentration_coefficient(positive, -positive, weights[: len(positive)]),
        -st.gini(positive, weights[: len(positive)]),
    )
    assert -1.0 <= st.concentration_coefficient(tax, y_pc, weights) <= 1.0


def test_degenerate_cases():
    assert np.isnan(st.gini([0.0, 0.0], [1.0, 1.0]))
    assert np.isnan(st.concentration_coefficient([0.0, 0.0], [1.0, 2.0]))
    np.testing.assert_array_equal(st.per_capita([3.0, 4.0], [0, 2]), [0.0, 2.0])
