"""Accises ad valorem par produit (``generate_excise_variables``), sans données."""

from openfisca_core.model_api import YEAR, Variable
from openfisca_core.parameters import ParameterNode
from openfisca_core.simulations import SimulationBuilder

from openfisca_ceq import CountryTaxBenefitSystem, entities
from openfisca_ceq.tools.indirect_taxation.variables_generator import (
    generate_excise_variables,
)


def build_system():
    system = CountryTaxBenefitSystem()
    for code in ("02_2", "01_2"):
        system.add_variable(
            type(
                f"depenses_ht_poste_{code}",
                (Variable,),
                {
                    "value_type": float,
                    "entity": entities.Household,
                    "definition_period": YEAR,
                    "label": code,
                },
            )
        )
    # Le cœur n'a pas de paramètres d'impôts indirects : arbre minimal à la place.
    system.parameters = ParameterNode(
        "",
        data={
            "prelevements_obligatoires": {
                "impots_indirects": {
                    "droits_accises": {
                        "tabacs": {"values": {"2013-01-01": 0.45, "2018-01-01": 0.5}},
                        "cafe": {"values": {"2013-01-01": 0.05}},
                    }
                }
            }
        },
    )
    system._parameters_at_instant_cache = {}
    generate_excise_variables(
        system,
        {"02.2": "droits_accises.tabacs", "01.2": "droits_accises.cafe"},
    )
    return system


def calculate(system, period, tabac, cafe):
    situation = {
        "persons": {"p": {}},
        "households": {
            "h": {
                "personnes_de_reference": ["p"],
                "depenses_ht_poste_02_2": {period: tabac},
                "depenses_ht_poste_01_2": {period: cafe},
            }
        },
    }
    simulation = SimulationBuilder().build_from_entities(system, situation)
    return simulation.calculate("droits_accises", period)[0]


def test_accise_incluse_dans_le_prix_hors_tva():
    system = build_system()
    # 150 hors TVA = 100 de base + 50 d'accise (50 %) ; 105 = 100 + 5 (5 %)
    assert abs(calculate(system, "2021", 150, 105) - 55) < 1e-6


def test_taux_sans_valeur_a_la_date_donne_zero():
    system = build_system()
    assert calculate(system, "2011", 150, 105) == 0
