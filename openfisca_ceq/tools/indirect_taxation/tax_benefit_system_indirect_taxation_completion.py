import logging

from openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature import (
    build_label_by_code_coicop,
    build_tax_rate_by_code_coicop,
)
from openfisca_ceq.tools.indirect_taxation.excise_overrides import (
    apply_excise_overrides,
    load_excise_overrides,
)
from openfisca_ceq.tools.indirect_taxation.variables_generator import (
    generate_ad_valorem_tax_variables,
    generate_depenses_ht_postes_variables,
    generate_excise_variables,
    generate_fiscal_base_variables,
    generate_postes_variables,
    generate_tariff_base_variables,
    generate_tariff_variables,
)

log = logging.getLogger(__name__)


indirect_tax_by_country = {
    "cote_d_ivoire": ["tva", "droits_douane"],
    "mali": ["tva", "droits_douane"],
    "senegal": ["tva", "droits_douane"],
}


# Accises (décision Q220 a, 27/12/2026) : taux légaux par produit de la nomenclature.
# Pour chaque pays : colonne de la nomenclature (Produits_<CODE>.xlsx) qui porte la
# catégorie d'accise du produit, et chemin du taux, pour chaque catégorie, sous
# ``prelevements_obligatoires.impots_indirects`` du système pays. Les taux, leurs dates
# et leurs références légales sont ceux des paquets pays (openfisca-senegal
# ``droits_accises.yaml``, openfisca-mali ``iscp.yaml``, openfisca-cote-d-ivoire
# ``droits_accises/``). Seules les accises ad valorem sont couvertes.
excise_by_country = {
    "cote_d_ivoire": (
        "excise tax",
        {
            # CGI, art. 418-III (taux unique des tabacs)
            "tabac": "droits_accises.tabacs",
        },
    ),
    "mali": (
        "iscp",
        {
            # CGI, art. 240 et décrets fixant les taux de l'ISCP (tabacs)
            "tabacs": "iscp.tabacs",
        },
    ),
    "senegal": (
        "taxes_specifiques",
        {
            # CGI (loi n° 2012-31), art. 408-444 et lois de finances ultérieures
            "tabac_cigarettes": "droits_accises.tabacs",
            "biere_autres_boissons_alcoolisees_et_malt": "droits_accises.alcools",
            "boissons_gazeuses": "droits_accises.autres_boissons",
            # café et thé : même taux (5 %) depuis 2013 ; le taux du café est retenu
            "cafe_et_the": "droits_accises.cafe",
            "autres_corps_gras": "droits_accises.corps_gras_autres",
            "parfums": "droits_accises.cosmetiques",
        },
    ),
}

# Catégories de la nomenclature sans taux légal ad valorem dans le paquet pays :
# non calculées, signalées à chaque construction.
excise_categories_without_rate_by_country = {
    "senegal": {
        "transports_0.23": "taux de 23 % sans texte retrouvé ; la taxe sur les "
        "produits pétroliers est spécifique (par litre)",
        "rutel": "RUTEL (redevance sur les télécommunications) absente des "
        "paramètres d'openfisca-senegal",
    },
}


def excise_parameter_by_code_coicop(country, tax_rate_by_code_coicop):
    """Code COICOP dédoublonné -> chemin du taux d'accise, d'après la nomenclature.

    ``tax_rate_by_code_coicop`` est la table lue par ``build_tax_rate_by_code_coicop``
    avec la colonne d'accise du pays (même lecture que la TVA et la douane, pour que les
    codes dédoublonnés coïncident).
    """
    if country not in excise_by_country:
        return {}
    column, parameter_by_category = excise_by_country[country]
    if tax_rate_by_code_coicop.empty or column not in tax_rate_by_code_coicop.columns:
        return {}
    without_rate = excise_categories_without_rate_by_country.get(country, {})
    result = {}
    for code_coicop, category in tax_rate_by_code_coicop.set_index("code_coicop")[
        column
    ].items():
        if category in ("exonere", "nan", ""):
            continue
        if category in parameter_by_category:
            result[code_coicop] = parameter_by_category[category]
        else:
            log.warning(
                f"Accise non calculée ({country}, poste {code_coicop}, catégorie "
                f"{category!r}) : {without_rate.get(category, 'catégorie sans taux')}"
            )
    return result


def country_tax_rate_by_code_coicop(country, filter_expression="bien_durable == 0"):
    """Table des postes du pays (code dédoublonné, libellé, TVA, douane, accise).

    Même lecture que ``add_coicop_item_to_tax_benefit_system`` ; ne lit que la
    nomenclature ``Produits_<CODE>.xlsx`` (pas de données d'enquête).
    """
    # Copie : la liste du module ne doit pas être modifiée d'un appel à l'autre.
    tax_variables = list(indirect_tax_by_country.get(country, []))
    if "droits_douane" in tax_variables and "part_importation" not in tax_variables:
        tax_variables.append("part_importation")
    fillna = {"part_importation": 0} if "part_importation" in tax_variables else {}
    if country in excise_by_country:
        excise_column = excise_by_country[country][0]
        tax_variables.append(excise_column)
        fillna[excise_column] = "exonere"
    fillna = fillna or None
    return build_tax_rate_by_code_coicop(
        country, tax_variables, fillna=fillna, filter_expression=filter_expression
    )


def add_coicop_item_to_tax_benefit_system(tax_benefit_system, country):
    filter_expression = "bien_durable == 0"
    label_by_code_coicop = (
        build_label_by_code_coicop(country, filter_expression=filter_expression)
        .filter(["label_variable"])
        .reset_index()
        .rename(columns={"deduplicated_code_coicop": "code_coicop"})
        .set_index("code_coicop")
        .to_dict()["label_variable"]
    )
    log.debug(label_by_code_coicop)
    log.debug(tax_benefit_system.variables.keys())
    generate_postes_variables(tax_benefit_system, label_by_code_coicop)
    tax_rate_by_code_coicop = country_tax_rate_by_code_coicop(
        country, filter_expression=filter_expression
    )
    # Surcharges par produit (Q252 b) : prioritaires sur la colonne de la nomenclature.
    excise_rate_by_code_coicop = apply_excise_overrides(
        country,
        tax_rate_by_code_coicop,
        excise_parameter_by_code_coicop(country, tax_rate_by_code_coicop),
        load_excise_overrides(country),
    )
    tax_name = "tva"
    null_rates = ["exonere"]
    # L'accise est retirée avant la douane : elle est assise sur la valeur droits de
    # douane compris (openfisca-ceq-afrique-ouest#61, lacune 5).
    generate_depenses_ht_postes_variables(
        tax_benefit_system,
        tax_name,
        tax_rate_by_code_coicop,
        null_rates=null_rates,
        excise_rate_by_code_coicop=excise_rate_by_code_coicop,
    )
    generate_fiscal_base_variables(
        tax_benefit_system, tax_name, tax_rate_by_code_coicop, null_rates
    )
    generate_tariff_base_variables(
        tax_benefit_system, "droits_douane", tax_rate_by_code_coicop, null_rates
    )
    generate_ad_valorem_tax_variables(
        tax_benefit_system, tax_name, tax_rate_by_code_coicop, null_rates
    )
    generate_tariff_variables(
        tax_benefit_system, "droits_douane", tax_rate_by_code_coicop, null_rates
    )
    # Surcharges par produit (Q252 b) : prioritaires sur la colonne de la nomenclature.
    generate_excise_variables(tax_benefit_system, excise_rate_by_code_coicop)
