"""Surcharges d'accise par produit (décision Q252 b, 28/12/2026).

Un fichier CSV par pays, ``<pays>.csv`` dans ce dossier, prioritaire sur la colonne
d'accise de la nomenclature (``Produits_<CODE>.xlsx``). Ordre de lecture :
``docs/indirect-taxation.md``, section « Accises ». Ce module ne lit pas les
nomenclatures : il se teste sans données.
"""

import logging
import re
from pathlib import Path

import pandas as pd

from openfisca_ceq.tools.indirect_taxation.variables_generator import ExciseRate

log = logging.getLogger(__name__)

excise_overrides_directory = Path(__file__).parent
EXCISE_OVERRIDE_COLUMNS = [
    "code_coicop",
    "libelle",
    "accise",
    "date_effet",
    "texte",
    "article",
    "source",
    "commentaire",
]


def load_excise_overrides(country, directory=None):
    """Surcharges d'accise du pays (table vide si le pays n'a pas de fichier).

    Colonnes : ``code_coicop`` (code de la nomenclature, colonne
    ``nouveau_code_coicop``), ``libelle`` (colonne ``label``), ``accise`` (chemin du
    taux sous ``prelevements_obligatoires.impots_indirects``, taux littéral, ``exonere``
    ou ``lacune``), ``date_effet``, ``texte``, ``article``, ``source``, ``commentaire``.
    """
    path = Path(directory or excise_overrides_directory) / f"{country}.csv"
    if not path.exists():
        return pd.DataFrame(columns=EXCISE_OVERRIDE_COLUMNS)
    overrides = pd.read_csv(path, dtype=str).fillna("")
    missing = set(EXCISE_OVERRIDE_COLUMNS) - set(overrides.columns)
    assert not missing, f"{path} : colonnes manquantes {sorted(missing)}"
    for column in overrides.columns:
        overrides[column] = overrides[column].str.strip()
    unsourced = overrides.loc[overrides.source == "", "libelle"].tolist()
    assert not unsourced, f"{path} : lignes sans source {unsourced}"
    duplicated = overrides.duplicated(["code_coicop", "libelle"])
    assert not duplicated.any(), (
        f"{path} : produits en double {overrides.loc[duplicated, 'libelle'].tolist()}"
    )
    return overrides[EXCISE_OVERRIDE_COLUMNS]


# Poste mixte pondéré (décision Q257 a) : ``<part_parametre>*<parametre>+<part_fixe>``,
# par exemple ``0.5978*iscp.tabacs+0.2011`` (part de dépense sur un paramètre qui varie
# dans le temps + taux constant pondéré de l'autre produit du poste).
LINEAR_COMBINATION = re.compile(
    r"^(?P<scale>\d*\.?\d+)\*(?P<parameter>[a-z_][\w.]*)\+(?P<offset>\d*\.?\d+)$"
)


def excise_rate_from_override(row):
    """``ExciseRate`` d'une ligne de surcharge, ``None`` pour ``exonere``."""
    accise = row["accise"]
    date_effet = row["date_effet"] or None
    if accise == "exonere":
        return None
    match = LINEAR_COMBINATION.match(accise)
    if match:
        return ExciseRate(
            parameter=match["parameter"],
            scale=float(match["scale"]),
            offset=float(match["offset"]),
            date_effet=date_effet,
        )
    try:
        rate = float(accise)
    except ValueError:
        return ExciseRate(parameter=accise, date_effet=date_effet)
    assert date_effet, f"Taux littéral {accise} sans date d'effet ({row['libelle']})"
    return ExciseRate(rate=rate, date_effet=date_effet)


def matching_codes(tax_rate_by_code_coicop, row):
    """Codes dédoublonnés de la nomenclature qui portent le code et le libellé de ``row``."""
    base_code = tax_rate_by_code_coicop.code_coicop.str.replace(
        r"_item_\d+$", "", regex=True
    )
    return tax_rate_by_code_coicop.loc[
        (base_code == row["code_coicop"].strip("0"))
        & (tax_rate_by_code_coicop.label_variable == row["libelle"]),
        "code_coicop",
    ].tolist()


def orphan_excise_overrides(tax_rate_by_code_coicop, overrides):
    """Lignes de surcharge qui ne trouvent pas leur produit dans la nomenclature."""
    if overrides.empty:
        return overrides
    found = overrides.apply(
        lambda row: bool(matching_codes(tax_rate_by_code_coicop, row)), axis=1
    )
    return overrides.loc[~found]


def apply_excise_overrides(country, tax_rate_by_code_coicop, excise_by_code, overrides):
    """Applique les surcharges à la correspondance tirée de la nomenclature.

    Un produit est repéré par son code et son libellé dans la nomenclature (les codes
    dédoublonnés ``_item_n`` dépendent de l'ordre des lignes). ``lacune`` laisse la
    nomenclature en l'état et le signale ; une ligne sans produit est signalée.
    """
    result = dict(excise_by_code)
    if overrides.empty or tax_rate_by_code_coicop.empty:
        return result
    for _, row in overrides.iterrows():
        matches = matching_codes(tax_rate_by_code_coicop, row)
        if not matches:
            log.warning(
                f"Surcharge d'accise sans produit ({country}) : "
                f"{row['code_coicop']} {row['libelle']!r}"
            )
            continue
        if row["accise"] == "lacune":
            log.warning(
                f"Lacune d'accise ({country}, {row['libelle']!r}) : "
                f"{row['commentaire'] or row['source']}"
            )
            continue
        rate = excise_rate_from_override(row)
        for code_coicop in matches:
            if rate is None:
                result.pop(code_coicop, None)
            else:
                result[code_coicop] = rate
    return result
