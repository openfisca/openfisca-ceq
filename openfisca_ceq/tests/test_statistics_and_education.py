"""Tests sans données des déciles par tête et des coûts unitaires d'éducation.

Les déciles (``variables/statistics.py``) sont des statistiques multi-ménages : un cas
YAML à un ménage ne les exerce pas. Ils dépendent aussi de ``household_weight`` et
``number_of_people_per_household``, fournis par les paquets pays (pas par le cœur) :
on les injecte ici comme variables d'entrée minimales.
"""

import numpy as np
import pytest
from openfisca_core.model_api import YEAR, Variable
from openfisca_core.simulations import SimulationBuilder

from openfisca_ceq import CountryTaxBenefitSystem, entities
from openfisca_ceq.tools.tax_benefit_system_ceq_completion import (
    add_ceq_education_unit_cost,
)

PERIOD = "2017"


class household_weight(Variable):
    value_type = float
    entity = entities.Household
    definition_period = YEAR
    label = "Household weight (test stub)"
    default_value = 1.0


class number_of_people_per_household(Variable):
    value_type = int
    entity = entities.Household
    definition_period = YEAR
    label = "Number of people per household (test stub)"

    def formula(household, period):
        return household.nb_persons()


def build_simulation(tax_benefit_system, households, persons=None):
    """Un ménage par entrée de ``households`` ; une personne de référence chacun."""
    persons = persons or {}
    situation = {"persons": {}, "households": {}}
    for index, household in enumerate(households):
        person_id = f"p{index}"
        situation["persons"][person_id] = {
            name: {PERIOD: value} for name, value in persons.get(index, {}).items()
        }
        situation["households"][f"h{index}"] = {
            "personnes_de_reference": [person_id],
            **{name: {PERIOD: value} for name, value in household.items()},
        }
    return SimulationBuilder().build_from_entities(tax_benefit_system, situation)


@pytest.fixture(scope="module")
def tax_benefit_system():
    system = CountryTaxBenefitSystem()
    system.add_variable(household_weight)
    system.add_variable(number_of_people_per_household)
    return system


# Déciles


DECILE_VARIABLES_BY_INCOME = {
    "decile_disposable_income_per_capita": "disposable_income",
    "decile_market_income_per_capita": "market_income",
    "decile_consumable_income_per_capita": "consumable_income",
    "decile_final_income_per_capita": "final_income",
    "decile_gross_income_per_capita": "gross_income",
    "decile_market_income_plus_pensions_per_capita": "market_income_plus_pensions",
}


@pytest.mark.parametrize(
    ("decile_variable", "income_variable"), DECILE_VARIABLES_BY_INCOME.items()
)
def test_deciles_rank_households_by_income(
    tax_benefit_system, decile_variable, income_variable
):
    # 10 ménages de poids égal, revenus distincts présentés dans le désordre :
    # chacun occupe son propre décile, dans l'ordre du revenu.
    incomes = [700, 100, 1000, 300, 200, 900, 500, 400, 800, 600]
    simulation = build_simulation(
        tax_benefit_system, [{income_variable: income} for income in incomes]
    )
    deciles = simulation.calculate(decile_variable, PERIOD)
    expected = np.argsort(np.argsort(incomes)) + 1
    np.testing.assert_array_equal(deciles, expected)


def test_deciles_use_weights(tax_benefit_system):
    # Le ménage le plus pauvre pèse la moitié de la population : il remplit les
    # 5 premiers déciles, le ménage suivant est donc au-delà du 5e.
    incomes = [100 * (rank + 1) for rank in range(10)]
    weights = [9] + [1] * 9
    simulation = build_simulation(
        tax_benefit_system,
        [
            {"final_income": income, "household_weight": weight}
            for income, weight in zip(incomes, weights, strict=True)
        ],
    )
    deciles = simulation.calculate("decile_final_income_per_capita", PERIOD)
    assert deciles[0] <= 5
    assert deciles[1] > 5
    assert list(deciles) == sorted(deciles)


def test_deciles_with_fewer_households_than_deciles(tax_benefit_system):
    # Moins de 10 observations : pas de déciles (0), au lieu d'une erreur de
    # dépaquetage (régression).
    simulation = build_simulation(
        tax_benefit_system, [{"final_income": income} for income in (100, 200, 300)]
    )
    deciles = simulation.calculate("decile_final_income_per_capita", PERIOD)
    np.testing.assert_array_equal(deciles, [0, 0, 0])


def test_deciles_are_per_capita(tax_benefit_system):
    # Même revenu total, mais le ménage de 10 personnes est le plus pauvre par tête.
    households = [{"final_income": 1000} for _ in range(10)]
    households.append({"final_income": 1000, "number_of_people_per_household": 10})
    simulation = build_simulation(tax_benefit_system, households)
    deciles = simulation.calculate("decile_final_income_per_capita", PERIOD)
    assert deciles[-1] == deciles.min()
    assert deciles[-1] < deciles[0]


def test_decile_survey_income_is_deprecated_alias(tax_benefit_system):
    incomes = [700, 100, 1000, 300, 200, 900, 500, 400, 800, 600]
    simulation = build_simulation(
        tax_benefit_system,
        [{"market_income_plus_pensions": income} for income in incomes],
    )
    with pytest.warns(DeprecationWarning, match="removed in 3.0"):
        alias = simulation.calculate("decile_survey_income_per_capita", PERIOD)
    target = simulation.calculate(
        "decile_market_income_plus_pensions_per_capita", PERIOD
    )
    np.testing.assert_array_equal(alias, target)
    np.testing.assert_array_equal(alias, np.argsort(np.argsort(incomes)) + 1)


# Coûts unitaires d'éducation


UNIT_COST = {
    "pre_school": 10.0,
    "primary_education": 100.0,
    "secondary_education": 1000.0,
    "tertiary_education": 10000.0,
}


@pytest.fixture(scope="module")
def education_tax_benefit_system():
    system = CountryTaxBenefitSystem()
    add_ceq_education_unit_cost(system, UNIT_COST)
    return system


def test_education_unit_cost_variables_are_created(education_tax_benefit_system):
    variables = education_tax_benefit_system.variables
    assert "eleve_enseignement_niveau" in variables
    assert "eleve_enseignement_public" in variables
    for category in UNIT_COST:
        assert f"{category}_person" in variables
        assert variables[category].formulas  # entrée ménage devenue calculée


def test_education_unit_cost_valuation(education_tax_benefit_system):
    # Ménage 0 : deux élèves du public (primaire, secondaire) et un élève du privé
    # (supérieur, non valorisé). Ménage 1 : un enfant en préscolaire public.
    situation = {
        "persons": {
            "a": {
                "eleve_enseignement_niveau": {PERIOD: 1},
                "eleve_enseignement_public": {PERIOD: 1},
            },
            "b": {
                "eleve_enseignement_niveau": {PERIOD: 2},
                "eleve_enseignement_public": {PERIOD: 1},
            },
            "c": {
                "eleve_enseignement_niveau": {PERIOD: 3},
                "eleve_enseignement_public": {PERIOD: 0},
            },
            "d": {"eleve_enseignement_niveau": {PERIOD: 0}},
        },
        "households": {
            "h0": {"personnes_de_reference": ["a"], "enfants": ["b", "c"]},
            "h1": {"personnes_de_reference": ["d"], "school_fees": {PERIOD: 4}},
        },
    }
    simulation = SimulationBuilder().build_from_entities(
        education_tax_benefit_system, situation
    )

    def calc(name):
        return simulation.calculate(name, PERIOD)

    np.testing.assert_array_equal(calc("primary_education_person"), [100, 0, 0, 0])
    np.testing.assert_array_equal(calc("tertiary_education_person"), [0, 0, 0, 0])
    np.testing.assert_array_equal(calc("pre_school"), [0, 10])
    np.testing.assert_array_equal(calc("primary_education"), [100, 0])
    np.testing.assert_array_equal(calc("secondary_education"), [1000, 0])
    np.testing.assert_array_equal(calc("tertiary_education"), [0, 0])
    np.testing.assert_array_equal(calc("education_net_transfers"), [1100, 6])
