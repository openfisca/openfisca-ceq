"""Surcharges d'accise par produit (décision Q252 b), sans données."""

import configparser
import logging

import pandas as pd
import pytest
from openfisca_core.model_api import YEAR, Variable
from openfisca_core.parameters import ParameterNode
from openfisca_core.simulations import SimulationBuilder

from openfisca_ceq import CountryTaxBenefitSystem, entities
from openfisca_ceq.tools.indirect_taxation.excise_overrides import (
    EXCISE_OVERRIDE_COLUMNS,
    apply_excise_overrides,
    excise_rate_from_override,
    load_excise_overrides,
    orphan_excise_overrides,
)
from openfisca_ceq.tools.indirect_taxation.variables_generator import (
    ExciseRate,
    generate_excise_variables,
)

PAYS = ["senegal", "mali", "cote_d_ivoire"]


@pytest.mark.parametrize("country", PAYS)
def test_fichiers_livres_lisibles_et_sources(country):
    overrides = load_excise_overrides(country)
    assert not overrides.empty
    assert list(overrides.columns) == EXCISE_OVERRIDE_COLUMNS
    for _, row in overrides.iterrows():
        assert row["source"] and row["texte"] and row["article"], row["libelle"]
        if row["accise"] == "lacune":
            # Une lacune dit pourquoi elle reste ouverte.
            assert row["commentaire"], row["libelle"]
        else:
            # Lève si le taux littéral n'a pas de date d'effet.
            excise_rate_from_override(row)


def test_pays_sans_fichier_table_vide(tmp_path):
    assert load_excise_overrides("nulle_part", directory=tmp_path).empty


def test_ligne_sans_source_refusee(tmp_path):
    row = dict.fromkeys(EXCISE_OVERRIDE_COLUMNS, "")
    row.update(
        code_coicop="01.2", libelle="The", accise="0.05", date_effet="2013-01-01"
    )
    pd.DataFrame([row]).to_csv(tmp_path / "pays.csv", index=False)
    with pytest.raises(AssertionError, match="sans source"):
        load_excise_overrides("pays", directory=tmp_path)


def nomenclature():
    return pd.DataFrame(
        {
            # codes tels que lus par build_label_by_code_coicop : zéros de tête retirés
            "code_coicop": ["1.1.9_item_1", "1.1.9_item_2", "1.2", "2.2", "2.1"],
            "label_variable": ["Bouillon", "Sel", "The", "Tabac", "Biere"],
        }
    )


def overrides(*rows):
    table = []
    for code, libelle, accise, date_effet in rows:
        row = dict.fromkeys(EXCISE_OVERRIDE_COLUMNS, "")
        row.update(
            code_coicop=code,
            libelle=libelle,
            accise=accise,
            date_effet=date_effet,
            source="test",
        )
        table.append(row)
    return pd.DataFrame(table)


def test_surcharge_prioritaire_sur_la_nomenclature(caplog):
    from_nomenclature = {"1.2": "droits_accises.cafe", "2.2": "droits_accises.tabacs"}
    with caplog.at_level(logging.WARNING):
        result = apply_excise_overrides(
            "pays",
            nomenclature(),
            from_nomenclature,
            overrides(
                # produit non marqué : ajouté, repéré par code et libellé
                ("01.1.9", "Bouillon", "droits_accises.bouillons", ""),
                # produit mal marqué : remplacé
                ("01.2", "The", "droits_accises.the", ""),
                # exonération : retiré
                ("02.2", "Tabac", "exonere", ""),
                # lacune : nomenclature conservée, signalée
                ("02.1", "Biere", "lacune", ""),
                # produit absent de la nomenclature : signalé
                ("09.9", "Inconnu", "droits_accises.cafe", ""),
            ),
        )
    assert result == {
        "1.1.9_item_1": ExciseRate(parameter="droits_accises.bouillons"),
        "1.2": ExciseRate(parameter="droits_accises.the"),
    }
    assert from_nomenclature == {
        "1.2": "droits_accises.cafe",
        "2.2": "droits_accises.tabacs",
    }
    assert "Lacune d'accise" in caplog.text
    assert "sans produit" in caplog.text


def test_taux_litteral_exige_une_date():
    row = dict.fromkeys(EXCISE_OVERRIDE_COLUMNS, "")
    row.update(libelle="The", accise="0.05")
    with pytest.raises(AssertionError, match="sans date"):
        excise_rate_from_override(row)
    row["date_effet"] = "2021-07-11"
    assert excise_rate_from_override(row) == ExciseRate(
        rate=0.05, date_effet="2021-07-11"
    )


def build_system(excise_by_code, excise_parameters=None):
    system = CountryTaxBenefitSystem()
    for code in excise_by_code:
        system.add_variable(
            type(
                f"depenses_ht_poste_{code.replace('.', '_')}",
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
                    "droits_accises": excise_parameters
                    or {"tabacs": {"values": {"2013-01-01": 0.5}}}
                }
            }
        },
    )
    system._parameters_at_instant_cache = {}
    generate_excise_variables(system, excise_by_code)
    return system


def calculate(system, period, depenses_by_code):
    household = {"personnes_de_reference": ["p"]}
    for code, value in depenses_by_code.items():
        household[f"depenses_ht_poste_{code.replace('.', '_')}"] = {period: value}
    simulation = SimulationBuilder().build_from_entities(
        system, {"persons": {"p": {}}, "households": {"h": household}}
    )
    return simulation.calculate("droits_accises", period)[0]


def test_generateur_accepte_parametre_et_taux_litteral():
    system = build_system(
        {
            "02.2": ExciseRate(parameter="droits_accises.tabacs"),
            "01.1.9": ExciseRate(rate=0.15, date_effet="2021-01-01"),
        }
    )
    # 150 = 100 + 50 (50 %) ; 115 = 100 + 15 (15 %)
    assert abs(calculate(system, "2021", {"02.2": 150, "01.1.9": 115}) - 65) < 1e-6
    # Avant la date d'effet, le taux littéral vaut 0.
    assert abs(calculate(system, "2020", {"02.2": 150, "01.1.9": 115}) - 50) < 1e-6


def test_prorata_taxe_entree_en_cours_d_annee():
    """Q258 a : taux moyen pondéré par jours (bouillons du Sénégal, 15 % au 11/07/2021)."""
    system = build_system(
        {"01.1.9": ExciseRate(parameter="droits_accises.bouillons_alimentaires")},
        excise_parameters={
            "bouillons_alimentaires": {"values": {"2021-07-11": 0.15}},
        },
    )
    # 174 jours d'application sur 365 en 2021.
    rate = 0.15 * 174 / 365
    assert (
        abs(calculate(system, "2021", {"01.1.9": 100}) - 100 * rate / (1 + rate)) < 1e-6
    )
    # Année pleine ensuite, rien avant.
    assert abs(calculate(system, "2022", {"01.1.9": 115}) - 15) < 1e-6
    assert calculate(system, "2020", {"01.1.9": 115}) == 0


def test_prorata_plusieurs_taux_dans_l_annee():
    """Boissons de Côte d'Ivoire 2018 : rien le 01/01, 25 % jusqu'au 14/02, puis 17 %."""
    system = build_system(
        {"02.1": ExciseRate(parameter="droits_accises.bieres")},
        excise_parameters={
            "bieres": {"values": {"2018-01-02": 0.25, "2018-02-15": 0.17}},
        },
    )
    rate = (0 * 1 + 0.25 * 44 + 0.17 * 320) / 365
    assert (
        abs(calculate(system, "2018", {"02.1": 100}) - 100 * rate / (1 + rate)) < 1e-6
    )


def test_prorata_taux_litteral_date_en_cours_d_annee():
    system = build_system({"01.1.9": ExciseRate(rate=0.15, date_effet="2021-07-11")})
    rate = 0.15 * 174 / 365
    assert (
        abs(calculate(system, "2021", {"01.1.9": 100}) - 100 * rate / (1 + rate)) < 1e-6
    )


def test_taux_pondere_combinaison_lineaire():
    """Q257 a : poste mixte Mali, part de dépense tabac pondérant un paramètre qui varie."""
    row = dict.fromkeys(EXCISE_OVERRIDE_COLUMNS, "")
    row.update(
        libelle="Boissons alcoolisees et tabac",
        accise="0.597805*iscp.tabacs+0.201098",
    )
    assert excise_rate_from_override(row) == ExciseRate(
        parameter="iscp.tabacs", scale=0.597805, offset=0.201098
    )


def test_taux_pondere_valeur_a_un_instant():
    """Avant / après le relevéement du taux de tabac de 32 % à 37 % (Mali, décret 2022)."""
    system = build_system(
        {
            "02": ExciseRate(
                parameter="droits_accises.tabacs", scale=0.597805, offset=0.201098
            )
        },
        excise_parameters={
            "tabacs": {"values": {"2010-01-01": 0.32, "2022-09-30": 0.37}}
        },
    )
    rate_avant = 0.597805 * 0.32 + 0.201098
    rate_apres = 0.597805 * 0.37 + 0.201098
    assert (
        abs(
            calculate(system, "2021", {"02": 100}) - 100 * rate_avant / (1 + rate_avant)
        )
        < 1e-6
    )
    assert (
        abs(
            calculate(system, "2023", {"02": 100}) - 100 * rate_apres / (1 + rate_apres)
        )
        < 1e-6
    )


def test_surcharge_orpheline_detectee():
    table = overrides(
        ("01.1.9", "Bouillon", "droits_accises.bouillons", ""),
        ("09.9", "Inconnu", "droits_accises.cafe", ""),
        # libellé changé dans une nouvelle version de la nomenclature
        ("01.2", "Thé", "droits_accises.the", ""),
    )
    orphans = orphan_excise_overrides(nomenclature(), table)
    assert orphans.libelle.tolist() == ["Inconnu", "Thé"]


def country_nomenclature(country):
    """Nomenclature ``Produits_<CODE>.xlsx`` du pays ; test sauté si elle est absente (CI)."""
    try:
        from openfisca_ceq.tools.indirect_taxation.tax_benefit_system_indirect_taxation_completion import (
            country_tax_rate_by_code_coicop,
        )

        return country_tax_rate_by_code_coicop(country)
    except (configparser.Error, AssertionError, FileNotFoundError, KeyError) as error:
        pytest.skip(f"Nomenclature de {country} indisponible : {error}")


@pytest.mark.parametrize("country", PAYS)
def test_aucune_surcharge_orpheline(country):
    """Chaque surcharge trouve son produit dans la nomenclature (code et libellé).

    Lit seulement ``Produits_<CODE>.xlsx`` (configuration ``raw_data.ini``) ; sauté en CI.
    """
    orphans = orphan_excise_overrides(
        country_nomenclature(country), load_excise_overrides(country)
    )
    assert orphans.empty, (
        f"Surcharges sans produit ({country}) : "
        f"{orphans[['code_coicop', 'libelle']].values.tolist()}"
    )
