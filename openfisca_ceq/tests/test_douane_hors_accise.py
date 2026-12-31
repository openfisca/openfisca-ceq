"""Douane assise sur la valeur hors accise (openfisca-ceq-afrique-ouest#61, lacune 5), sans données.

Chaîne des prix d'un poste importé en partie et soumis à accise : valeur hors taxes v,
douane sur la part importée (v * s * d), accise sur la valeur droits de douane compris
(directive n° 03/2009/CM/UEMOA, art. 4 : à
l'importation, « valeur en douane majorée des droits et taxes perçus à l'entrée, à l'exception
de la TVA »), TVA sur le tout. Dépense TTC :
v * (1 + s * d) * (1 + t) * (1 + tva).
"""

import pandas as pd
from openfisca_core.model_api import YEAR, Variable
from openfisca_core.parameters import ParameterNode
from openfisca_core.simulations import SimulationBuilder

from openfisca_ceq import CountryTaxBenefitSystem, entities
from openfisca_ceq.tools.indirect_taxation.variables_generator import (
    generate_depenses_ht_postes_variables,
    generate_excise_variables,
    generate_tariff_base_variables,
    generate_tariff_variables,
)

TAUX = pd.DataFrame(
    {
        "code_coicop": ["02.2", "01.2"],
        "tva": ["normal", "normal"],
        "droits_douane": ["taux", "taux"],
        "part_importation": [0.5, 0.5],
    }
)


def build_system(excise_rate_by_code_coicop):
    system = CountryTaxBenefitSystem()
    for code in ("02_2", "01_2"):
        system.add_variable(
            type(
                f"poste_{code}",
                (Variable,),
                {
                    "value_type": float,
                    "entity": entities.Household,
                    "definition_period": YEAR,
                    "label": code,
                },
            )
        )
    system.parameters = ParameterNode(
        "",
        data={
            "prelevements_obligatoires": {
                "impots_indirects": {
                    "tva": {"normal": {"values": {"2000-01-01": 0.18}}},
                    "droits_douane": {"taux": {"values": {"2000-01-01": 0.2}}},
                    "droits_accises": {
                        "tabacs": {"values": {"2000-01-01": 0.5}},
                    },
                }
            }
        },
    )
    system._parameters_at_instant_cache = {}
    generate_depenses_ht_postes_variables(
        system,
        "tva",
        TAUX,
        null_rates=["exonere"],
        excise_rate_by_code_coicop=excise_rate_by_code_coicop,
    )
    generate_tariff_base_variables(system, "droits_douane", TAUX, ["exonere"])
    generate_tariff_variables(system, "droits_douane", TAUX, ["exonere"])
    generate_excise_variables(system, {"02.2": "droits_accises.tabacs"})
    return system


def calculate(system, variables):
    # v = 100 sur chaque poste : tabac 100 * 1,1 * 1,5 * 1,18 = 194,7 ; café 100 * 1,1 * 1,18 = 129,8
    situation = {
        "persons": {"p": {}},
        "households": {
            "h": {
                "personnes_de_reference": ["p"],
                "poste_02_2": {"2021": 194.7},
                "poste_01_2": {"2021": 129.8},
            }
        },
    }
    simulation = SimulationBuilder().build_from_entities(system, situation)
    return {name: simulation.calculate(name, "2021")[0] for name in variables}


def test_douane_assise_hors_accise():
    resultat = calculate(
        build_system({"02.2": "droits_accises.tabacs"}),
        [
            "depenses_ht_hd_poste_02_2",
            "depenses_ht_poste_02_2",
            "droits_accises",
            "droits_douane",
        ],
    )
    assert abs(resultat["depenses_ht_hd_poste_02_2"] - 100) < 1e-6
    assert abs(resultat["depenses_ht_poste_02_2"] - 165) < 1e-6
    assert abs(resultat["droits_accises"] - 55) < 1e-6
    # 10 de douane sur chaque poste (100 * 0,5 * 0,2)
    assert abs(resultat["droits_douane"] - 20) < 1e-6


def test_sans_accises_comportement_inchange():
    resultat = calculate(
        build_system(None), ["depenses_ht_hd_poste_02_2", "droits_douane"]
    )
    # Ancien calcul : l'accise reste dans la valeur en douane du tabac (165 / 1,1 = 150).
    assert abs(resultat["depenses_ht_hd_poste_02_2"] - 150) < 1e-6
    assert abs(resultat["droits_douane"] - 25) < 1e-6
