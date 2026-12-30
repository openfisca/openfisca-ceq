import configparser
import logging
import os

import pandas as pd
from openfisca_policy.coicop import build_raw_coicop_nomenclature

from openfisca_ceq.tools.config_directory import config_directory

# Configuration directory: openfisca-data-manager 7.8 order (legacy openfisca-survey-manager as fallback)
config_files_directory = str(config_directory())


log = logging.getLogger(__name__)


config_parser = configparser.ConfigParser()
config_parser.read(os.path.join(config_files_directory, "raw_data.ini"))
consumption_items_directory = config_parser.get("ceq", "consumption_items_directory")
assert os.path.exists(consumption_items_directory), (
    f"Consumption items directory {consumption_items_directory} does not exists, please create it and add countries consumption items files"
)


def _load_country_code_by_country():
    """Table pays -> code pays, pilotée par la config (cœur agnostique du pays).

    Lue depuis l'option ``country_codes`` de la section ``[ceq]`` de ``raw_data.ini``,
    au format ``senegal:SEN,mali:MLI,cote_d_ivoire:CIV``. Absente, la table est vide :
    les codes sont alors exigés par l'appelant (cf. :func:`country_code`).
    """
    raw = config_parser.get("ceq", "country_codes", fallback=None)
    if not raw:
        return {}
    mapping = {}
    for pair in raw.split(","):
        country, _, code = pair.partition(":")
        if country.strip():
            mapping[country.strip()] = code.strip()
    return mapping


country_code_by_country = _load_country_code_by_country()


def country_code(country):
    """Code pays, avec message clair si la config ne le fournit pas."""
    try:
        return country_code_by_country[country]
    except KeyError:
        raise KeyError(
            f"Code pays absent pour {country!r}. Renseignez l'option 'country_codes' de la "
            "section [ceq] de raw_data.ini (ex. 'senegal:SEN,mali:MLI,"
            "cote_d_ivoire:CIV')."
        ) from None


def build_label_by_code_coicop(
    country,
    additional_variables=None,
    new_code_coicop_variable="nouveau__code",
    fillna=None,
    filter_expression=None,
):
    if fillna is None:
        fillna = {}
    consumption_items_file_path = os.path.join(
        consumption_items_directory,
        f"Produits_{country_code(country)}.xlsx",
    )
    if additional_variables is None:
        additional_variables = []
    consumption_items = pd.read_excel(consumption_items_file_path)
    consumption_items = number_consumption_items(
        consumption_items, new_code_coicop_variable
    )
    # Le filtre et le retrait des lignes incomplètes viennent APRÈS la numérotation : un produit garde
    # le même poste (``<code>_item_<k>``) quel que soit le sous-ensemble demandé (données : toutes les
    # lignes ; variables : non durables ; taux : non durables à taux renseignés).
    if filter_expression is not None:
        consumption_items = consumption_items.query(filter_expression).copy()
    label_by_code_coicop = (
        consumption_items.rename(
            columns={
                "label": "label_variable",
                "nom_variable_format_wide": "variable_name",
            }
        )
        .set_index("deduplicated_code_coicop")
        .filter(
            ["label_variable", "code_coicop", "variable_name", *additional_variables]
        )
        .fillna(fillna)
        .dropna()
        .astype(str)
    )
    assert not label_by_code_coicop.index.duplicated().any()
    return label_by_code_coicop.copy()


def number_consumption_items(
    consumption_items, new_code_coicop_variable="nouveau__code"
):
    """Numérote les produits d'une nomenclature : colonne ``deduplicated_code_coicop``.

    Code COICOP débarrassé de ses zéros de tête et de queue ; s'il est porté par plusieurs produits,
    suffixe ``_item_<k>``, k suivant l'ordre des lignes du fichier (tri stable). La numérotation est
    faite une seule fois, sur toutes les lignes à code et libellé renseignés, avant tout filtre : elle
    ne dépend donc pas du sous-ensemble de lignes que demande l'appelant. Lignes triées par code.
    """
    if new_code_coicop_variable is not None:
        consumption_items = consumption_items.drop(columns=["code_coicop"]).rename(
            columns={"nouveau_code_coicop": "code_coicop"}
        )
    numbered = consumption_items.dropna(subset=["label", "code_coicop"]).copy()
    numbered["code_coicop"] = numbered.code_coicop.astype(str)
    numbered = numbered.sort_values("code_coicop", kind="stable")
    numbered["code_coicop"] = numbered.code_coicop.str.strip("0")
    rank = numbered.groupby("code_coicop", sort=False).cumcount() + 1
    count = numbered.groupby("code_coicop", sort=False).code_coicop.transform("size")
    numbered["deduplicated_code_coicop"] = numbered.code_coicop.where(
        count == 1, numbered.code_coicop + "_item_" + rank.astype(str)
    )
    assert not numbered.deduplicated_code_coicop.duplicated().any()
    return numbered


def build_complete_label_coicop_data_frame(country, file_path=None, deduplicate=True):
    label_by_code_coicop = build_label_by_code_coicop(country)
    raw_coicop_nomenclature = build_raw_coicop_nomenclature()
    completed_label_coicop = (
        label_by_code_coicop.reset_index()
        .merge(raw_coicop_nomenclature, on="code_coicop", how="left")
        .filter(
            items=[
                "label_division",
                "label_groupe",
                "label_classe",
                "label_sous_classe",
                "label_poste",
                "label_variable",
                "code_coicop",
                "deduplicated_code_coicop",
            ]
        )
    )

    if deduplicate:
        completed_label_coicop = completed_label_coicop.drop(
            "code_coicop", axis=1
        ).rename(columns={"deduplicated_code_coicop": "code_coicop"})

    if file_path:
        completed_label_coicop.to_csv(file_path)
    return completed_label_coicop


def build_tax_rate_by_code_coicop(
    country, tax_variables=None, fillna=None, filter_expression=None
):
    if fillna is None:
        fillna = {}
    assert tax_variables is not None
    label_by_code_coicop = (
        build_label_by_code_coicop(
            country,
            additional_variables=tax_variables,
            fillna=fillna,
            filter_expression=filter_expression,
        )
        .drop(columns="code_coicop")
        .reset_index()
        .rename(columns={"deduplicated_code_coicop": "code_coicop"})
    )
    assert "code_coicop" in label_by_code_coicop.columns
    return label_by_code_coicop.copy()
