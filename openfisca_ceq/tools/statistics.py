"""Statistiques CEQ sur tableaux (sans scénario ni système socio-fiscal).

Fonctions pures sur des tableaux ``numpy`` (ou ``pandas.Series``) : revenu par tête,
moyenne pondérée, Gini, parts du bas et du haut de la distribution, taux de pauvreté,
déciles, tableau par décile, incidence et parts de concentration par groupe,
coefficient de concentration.

Elles reprennent, à l'identique (écart relatif inférieur à 1e-12, voir
``openfisca_ceq/tests/test_tools_statistics.py``), les calculs aujourd'hui dispersés
dans les dépôts pays :

- ``ceq_tunisie.survey_scenario.compute_ceq_statistics`` : ``weighted_gini``,
  moyenne par tête, taux de pauvreté, moyennes et parts de population par décile ;
- ``openfisca_ceq_afrique_ouest.results.inequality`` : Gini, parts du bas et du haut
  (``openfisca_survey_manager.policy.statshelpers``), incidence et parts de
  concentration (sommes pondérées par groupe, comme ``compute_pivot_table``) ;
- la formule des variables ``decile_*_per_capita`` (``mark_weighted_percentiles``,
  ``method=2``).

Conventions :

- les poids sont des poids de personnes quand la statistique est « par tête »
  (``household_weight * number_of_people_per_household``, voir ``person_weights``) ;
- aucune fonction n'arrondit : l'arrondi est une affaire de présentation ;
- un total nul rend ``nan`` (Gini, coefficient de concentration).
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd
from openfisca_survey_manager.policy.statshelpers import (
    bottom_share as _bottom_share,
)
from openfisca_survey_manager.policy.statshelpers import (
    mark_weighted_percentiles,
)
from openfisca_survey_manager.policy.statshelpers import (
    top_share as _top_share,
)

__all__ = [
    "bottom_share",
    "concentration_coefficient",
    "concentration_shares",
    "decile_labels",
    "decile_table",
    "gini",
    "headcount",
    "incidence_by_group",
    "inequality_table",
    "per_capita",
    "person_weights",
    "top_share",
    "weighted_mean",
]


def _array(values) -> np.ndarray:
    return np.asarray(values, dtype=float)


def per_capita(values, people) -> np.ndarray:
    """Valeur par tête ; 0 pour un ménage sans personne.

    >>> per_capita([10.0, 9.0, 4.0], [2, 3, 0]).tolist()
    [5.0, 3.0, 0.0]
    """
    values, people = _array(values), _array(people)
    return np.divide(values, people, out=np.zeros_like(values), where=people > 0)


def person_weights(household_weight, people) -> np.ndarray:
    """Poids de personnes : poids du ménage multiplié par sa taille.

    >>> person_weights([1.5, 2.0], [2, 3]).tolist()
    [3.0, 6.0]
    """
    return _array(household_weight) * _array(people)


def weighted_mean(values, weights) -> float:
    """Moyenne pondérée.

    >>> weighted_mean([1.0, 3.0], [1.0, 3.0])
    2.5
    """
    values, weights = _array(values), _array(weights)
    return float((values * weights).sum() / weights.sum())


def _lorenz_index(values: np.ndarray, weights: np.ndarray, order: np.ndarray) -> float:
    # Aire sous la courbe (de Lorenz ou de concentration), par trapèzes.
    x, w = values[order], weights[order]
    cx = np.cumsum(x * w)
    if cx[-1] == 0:
        return np.nan
    cx0 = np.concatenate([[0.0], cx[:-1]])
    return float(1.0 - (w * (cx + cx0)).sum() / (w.sum() * cx[-1]))


def gini(values, weights=None) -> float:
    """Gini pondéré (aire de Lorenz par trapèzes) ; ``nan`` si le total est nul.

    Identique, au bruit d'arrondi près, à ``weighted_gini`` de ``ceq_tunisie`` et à
    ``gini`` (formule *fastgini*) de ``openfisca_survey_manager``.

    >>> gini([1.0, 1.0, 1.0])
    0.0
    >>> round(gini([0.0, 0.0, 1.0]), 12)
    0.666666666667
    """
    values = _array(values)
    weights = np.ones(len(values)) if weights is None else _array(weights)
    return _lorenz_index(values, weights, np.argsort(values, kind="mergesort"))


def concentration_coefficient(values, rank_by, weights=None) -> float:
    """Coefficient de concentration de ``values`` le long du classement par ``rank_by``.

    Les observations sont classées par ``rank_by`` croissant (à égalité de ``rank_by``,
    par ``values`` croissant) ; la courbe de concentration est ensuite intégrée comme la
    courbe de Lorenz. Vaut ``gini(values, weights)`` quand ``rank_by`` classe comme
    ``values``. Négatif pour un transfert concentré sur le bas de la distribution.

    >>> round(concentration_coefficient([0.0, 0.0, 1.0], rank_by=[3.0, 2.0, 1.0]), 12)
    -0.666666666667
    """
    values, rank_by = _array(values), _array(rank_by)
    weights = np.ones(len(values)) if weights is None else _array(weights)
    return _lorenz_index(values, weights, np.lexsort((values, rank_by)))


def bottom_share(values, share: float, weights=None) -> float:
    """Part du total détenue par la fraction ``share`` du bas (``statshelpers.bottom_share``)."""
    return float(
        _bottom_share(
            _array(values), share, weights=None if weights is None else _array(weights)
        )
    )


def top_share(values, share: float, weights=None) -> float:
    """Part du total détenue par la fraction ``share`` du haut (``statshelpers.top_share``)."""
    return float(
        _top_share(
            _array(values), share, weights=None if weights is None else _array(weights)
        )
    )


def headcount(values, poverty_line, weights) -> float:
    """Taux de pauvreté : part pondérée des observations strictement sous la ligne.

    >>> headcount([1.0, 2.0, 3.0], 2.5, [1.0, 1.0, 2.0])
    0.5
    """
    poor = (_array(values) < _array(poverty_line)).astype(float)
    return weighted_mean(poor, weights)


def decile_labels(values, weights, n: int = 10) -> np.ndarray:
    """Quantile (1 à ``n``) de chaque observation, comme les variables ``decile_*``.

    ``mark_weighted_percentiles`` avec ``method=2`` ; tout à 0 s'il y a moins
    d'observations que de quantiles.
    """
    return mark_weighted_percentiles(
        _array(values), np.arange(1, n + 1), _array(weights), method=2
    )


def decile_table(values, deciles, weights) -> pd.DataFrame:
    """Par décile : moyenne pondérée et part de la population (en %).

    Colonnes ``mean`` et ``population_share_pct`` ; index ``decile`` trié.
    """
    values, weights = _array(values), _array(weights)
    deciles = np.asarray(deciles)
    total = weights.sum()
    rows = {}
    for decile in np.unique(deciles):
        mask = deciles == decile
        w = weights[mask]
        rows[decile] = {
            "mean": float((values[mask] * w).sum() / w.sum()),
            "population_share_pct": float(100.0 * w.sum() / total),
        }
    table = pd.DataFrame.from_dict(rows, orient="index")
    table.index.name = "decile"
    return table


def _weighted_sums_by_group(
    columns: Mapping[str, object], groups, weights
) -> pd.DataFrame:
    weights = np.ones(len(np.asarray(groups))) if weights is None else _array(weights)
    frame = pd.DataFrame(
        {name: _array(values) * weights for name, values in columns.items()}
    )
    frame["group"] = np.asarray(groups)
    return frame.groupby("group").sum()


def incidence_by_group(tax, income, groups, weights=None) -> pd.Series:
    """Incidence par groupe : somme pondérée de ``tax`` sur somme pondérée de ``income``."""
    sums = _weighted_sums_by_group({"tax": tax, "income": income}, groups, weights)
    incidence = sums["tax"] / sums["income"]
    incidence.name = "incidence"
    return incidence


def concentration_shares(values, groups, weights=None) -> pd.Series:
    """Part de chaque groupe dans la somme pondérée de ``values``."""
    sums = _weighted_sums_by_group({"values": values}, groups, weights)["values"]
    shares = sums / sums.sum()
    shares.name = "concentration_share"
    return shares


def inequality_table(
    incomes: Mapping[str, object],
    weights,
    bottom: float = 0.4,
    top: float = 0.1,
) -> pd.DataFrame:
    """Gini, part des ``bottom`` du bas et des ``top`` du haut, par concept de revenu.

    Lignes ``Gini``, ``Bottom 40 %``, ``Top 10 %`` (selon ``bottom`` et ``top``),
    une colonne par concept, comme ``inequality_table`` d'afrique-ouest, sans arrondi.
    """
    bottom_label = f"Bottom {round(100 * bottom)} %"
    top_label = f"Top {round(100 * top)} %"
    data = {
        concept: {
            "Gini": gini(values, weights),
            bottom_label: bottom_share(values, bottom, weights),
            top_label: top_share(values, top, weights),
        }
        for concept, values in incomes.items()
    }
    return pd.DataFrame.from_dict(data).loc[["Gini", bottom_label, top_label]]
