"""``add_coicop_item_to_tax_benefit_system`` ne modifie pas ``indirect_tax_by_country``."""

from types import SimpleNamespace

import pandas as pd
import pytest

# Le module lit à l'import la configuration des nomenclatures (données non publiques) : sans elle, il échoue
# (section [ceq] absente, dossier introuvable) et le test est ignoré.
try:
    from openfisca_ceq.tools.indirect_taxation import (
        tax_benefit_system_indirect_taxation_completion as completion,
    )
except Exception as error:
    pytest.skip(f"nomenclatures non configurées : {error}", allow_module_level=True)


def test_liste_des_taxes_inchangee(monkeypatch):
    appels = []

    def label_by_code_coicop(country, filter_expression=None):
        return pd.DataFrame(
            {"deduplicated_code_coicop": ["01.1.1.1"], "label_variable": ["riz"]}
        ).set_index("deduplicated_code_coicop")

    def tax_rate_by_code_coicop(
        country, tax_variables, fillna=None, filter_expression=None
    ):
        appels.append((list(tax_variables), fillna))
        return pd.DataFrame()

    monkeypatch.setattr(completion, "build_label_by_code_coicop", label_by_code_coicop)
    monkeypatch.setattr(
        completion, "build_tax_rate_by_code_coicop", tax_rate_by_code_coicop
    )
    for name in [
        "generate_postes_variables",
        "generate_depenses_ht_postes_variables",
        "generate_fiscal_base_variables",
        "generate_tariff_base_variables",
        "generate_ad_valorem_tax_variables",
        "generate_tariff_variables",
        "generate_excise_variables",
    ]:
        monkeypatch.setattr(completion, name, lambda *args, **kwargs: None)

    avant = {
        pays: list(taxes) for pays, taxes in completion.indirect_tax_by_country.items()
    }
    for _ in range(2):
        completion.add_coicop_item_to_tax_benefit_system(
            SimpleNamespace(variables={}), "mali"
        )
    assert completion.indirect_tax_by_country == avant
    assert (
        appels[0]
        == appels[1]
        == (
            ["tva", "droits_douane", "part_importation", "iscp"],
            {"part_importation": 0, "iscp": "exonere"},
        )
    )


def test_correspondance_des_accises(caplog):
    table = pd.DataFrame(
        {
            "code_coicop": ["02.2", "01.2_item_1", "07.2.2", "01.1.1"],
            "taxes_specifiques": [
                "tabac_cigarettes",
                "cafe_et_the",
                "transports_0.23",
                "exonere",
            ],
        }
    )
    with caplog.at_level("WARNING"):
        result = completion.excise_parameter_by_code_coicop("senegal", table)
    assert result == {
        "02.2": "droits_accises.tabacs",
        "01.2_item_1": "droits_accises.cafe",
    }
    assert "transports_0.23" in caplog.text
    assert completion.excise_parameter_by_code_coicop("inconnu", table) == {}
