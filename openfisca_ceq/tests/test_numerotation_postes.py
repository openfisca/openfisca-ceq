"""Un produit garde le même poste ``<code>_item_<k>`` dans les trois appels de ``build_label_by_code_coicop``.

Données (toutes les lignes), variables (non durables) et taux (non durables à taux renseignés) étaient numérotés
séparément, après filtre et avec un tri non stable : un produit pouvait recevoir le poste (et le taux) d'un autre.
"""

import pandas as pd
import pytest

try:
    from openfisca_ceq.tools.indirect_taxation import (
        consumption_items_nomenclature as nomenclature,
    )
except Exception as error:  # configuration des nomenclatures absente
    pytest.skip(f"nomenclatures non configurées : {error}", allow_module_level=True)


PRODUITS = pd.DataFrame(
    {
        "prod_id": [1, 2, 3, 4, 5, 6, 7],
        "label": [
            "loyer payé",
            "chauffe-eau",
            "loyer imputé",
            "riz",
            "eau",
            "frigo",
            "fêtes",
        ],
        "code_coicop": ["x"] * 7,
        "nouveau_code_coicop": ["04.1", "04.1", "04.1", "01.1", "04.1", "05.3", "09.4"],
        "tva": [
            "taux_normal",
            "taux_normal",
            "exonere",
            "exonere",
            "taux_reduit",
            "taux_normal",
            None,
        ],
        "bien_durable": [0, 1, 0, 0, 0, 1, 0],
    }
)


@pytest.fixture
def produits(monkeypatch):
    monkeypatch.setattr(nomenclature.pd, "read_excel", lambda path: PRODUITS.copy())
    monkeypatch.setattr(nomenclature, "country_code", lambda country: "XXX")


def _poste_par_produit(frame):
    return {int(prod_id): poste for poste, prod_id in frame.prod_id.items()}


def test_meme_poste_dans_les_trois_appels(produits):
    donnees = nomenclature.build_label_by_code_coicop(
        "pays", additional_variables=["prod_id"]
    )
    variables = nomenclature.build_label_by_code_coicop(
        "pays", filter_expression="bien_durable == 0", additional_variables=["prod_id"]
    )
    taux = nomenclature.build_label_by_code_coicop(
        "pays",
        filter_expression="bien_durable == 0",
        additional_variables=["tva", "prod_id"],
    )
    poste_donnees = _poste_par_produit(donnees)
    poste_variables = _poste_par_produit(variables)
    poste_taux = _poste_par_produit(taux)
    for prod_id, poste in poste_variables.items():
        assert poste_donnees[prod_id] == poste
    for prod_id, poste in poste_taux.items():
        assert poste_variables[prod_id] == poste
    # numérotation dans l'ordre du fichier, sur toutes les lignes
    assert poste_donnees == {
        1: "4.1_item_1",
        2: "4.1_item_2",  # durable : numéroté, sans variable
        3: "4.1_item_3",
        5: "4.1_item_4",
        4: "1.1",
        6: "5.3",
        7: "9.4",
    }
    # le taux suit le produit
    assert taux.tva.to_dict() == {
        "1.1": "exonere",
        "4.1_item_1": "taux_normal",
        "4.1_item_3": "exonere",
        "4.1_item_4": "taux_reduit",
    }
    # produit sans taux : variable mais pas de taux (inchangé)
    assert 7 in poste_variables and 7 not in poste_taux


def test_tax_rate_by_code_coicop_suit_le_produit(produits):
    taux = nomenclature.build_tax_rate_by_code_coicop(
        "pays", ["tva", "prod_id"], filter_expression="bien_durable == 0"
    ).set_index("code_coicop")
    assert taux.loc["4.1_item_3", "prod_id"] == "3"
    assert taux.loc["4.1_item_3", "tva"] == "exonere"


@pytest.mark.parametrize("country", sorted(nomenclature.country_code_by_country))
def test_nomenclatures_reelles(country):
    """Sur les nomenclatures configurées : code produit -> poste -> taux, sans rupture."""
    try:
        donnees = nomenclature.build_label_by_code_coicop(
            country, additional_variables=["prod_id"]
        )
    except FileNotFoundError as error:
        pytest.skip(str(error))
    variables = nomenclature.build_label_by_code_coicop(
        country, filter_expression="bien_durable == 0", additional_variables=["prod_id"]
    )
    taux = nomenclature.build_label_by_code_coicop(
        country,
        filter_expression="bien_durable == 0",
        additional_variables=["tva", "prod_id"],
    )
    assert (
        donnees.loc[variables.index, "prod_id"].tolist() == variables.prod_id.tolist()
    )
    assert variables.loc[taux.index, "prod_id"].tolist() == taux.prod_id.tolist()
