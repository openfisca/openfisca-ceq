import logging
from dataclasses import dataclass

from openfisca_core import periods
from openfisca_core.errors import ParameterNotFoundError
from openfisca_core.model_api import YEAR, Variable
from slugify import slugify

log = logging.getLogger(__name__)


GLOBAL_YEAR_START = 1994
GLOBAL_YEAR_STOP = 2019


def generate_postes_variables(tax_benefit_system, label_by_code_coicop):
    """Generate COICOP item of consumption (poste de consommation)

    :param TaxBenfitSystem tax_benefit_system: the tax and benefit system to create the items variable for
    :param dict label_by_code_coicop: Coicop item number and item description
    """
    item_variables = []
    for code_coicop, label in label_by_code_coicop.items():
        class_name = "poste_{}".format(slugify(code_coicop, separator="_"))
        log.info(f"Creating variable {class_name} with label {label}")
        # Trick to create a class with a dynamic name.
        entity = tax_benefit_system.entities_by_singular()["household"]
        tax_benefit_system.add_variable(
            type(
                class_name,
                (Variable,),
                {
                    "definition_period": YEAR,
                    "entity": entity,
                    "label": label,
                    "value_type": float,
                },
            )
        )
        item_variables.append(class_name)

    generate_total_consumption(tax_benefit_system, item_variables)


def generate_total_consumption(
    tax_benefit_system, item_variables, consumption_variable_name="consumption"
):
    def formula(household, period):
        return sum(household(variable, period) for variable in item_variables)

    definitions_by_name = {
        "definition_period": YEAR,
        "value_type": float,
        "entity": tax_benefit_system.entities_by_singular()["household"],
        "label": "Consommation",
    }
    definitions_by_name.update({"formula": formula})
    tax_benefit_system.add_variable(
        type(consumption_variable_name, (Variable,), definitions_by_name)
    )


def generate_depenses_ht_postes_variables(
    tax_benefit_system,
    tax_name,
    tax_rate_by_code_coicop,
    null_rates=None,
    excise_rate_by_code_coicop=None,
):
    """Create depenses_ht_poste_code_coicop variables for every code_coicop
    assuming no code coicop dies and resucitates over time

    :param tax_benefit_system: the tax benefit system that will host the generated variables
    :type tax_benefit_system: TaxBenefitSystem
    :param tax_name: The name of the proportional ad valorem tax
    :type tax_name: str
    :param tax_rate_by_code_coicop: The tax rates for every COICOP code
    :type tax_rate_by_code_coicop: DataFrame
    :param null_rates: The values of the tax rates corresponding to exemption, defaults to []
    :type null_rates: list, optional
    :param excise_rate_by_code_coicop: code COICOP dédoublonné -> taux d'accise (chemin
        ``str`` ou ``ExciseRate``). Les postes présents ont un prix hors TVA qui inclut
        l'accise, assise sur la valeur droits de douane compris : la dépense hors taxes et
        hors douane retire l'accise avant la douane (openfisca-ceq-afrique-ouest#61,
        lacune 5). Sans ce dictionnaire, ou hors de lui, rien ne change.
    :type excise_rate_by_code_coicop: dict, optional
    """
    # Almost identical to openfisca-france-indirect-taxation eponymous function
    if null_rates is None:
        null_rates = []
    excise_rate_by_code_coicop = {
        str(code): rate for code, rate in (excise_rate_by_code_coicop or {}).items()
    }
    reference_rates = sorted(tax_rate_by_code_coicop[tax_name].unique())

    functions_by_name_by_poste = {}
    postes_coicop_all = set()

    for tax_rate in reference_rates:
        functions_by_name = {}

        year_stop_by_year_start = {GLOBAL_YEAR_START: GLOBAL_YEAR_STOP}

        for year_start, year_stop in year_stop_by_year_start.items():
            filter_expression = f"({tax_name} == @tax_rate)"
            postes_coicop = sorted(
                tax_rate_by_code_coicop.query(filter_expression)["code_coicop"].astype(
                    str
                )
            )

            log.debug(
                f"Creating fiscal category {tax_name} - {tax_rate} (starting in {year_start} and ending in {year_stop}) pre-tax expenses for the following products {postes_coicop}"
            )

            for poste_coicop in postes_coicop:
                selection = tax_rate_by_code_coicop.query(filter_expression).query(
                    "code_coicop == @poste_coicop"
                )
                assert len(selection) == 1, selection
                tariff = selection["droits_douane"].astype(str)
                imported_share = selection["part_importation"].astype(float)
                dated_func_ht_hd = depenses_ht_hd_postes_function_creator(
                    poste_coicop,
                    tax_rate,
                    tariff=tariff.values[0],
                    imported_share=imported_share.values[0],
                    year_start=year_start,
                    null_rates=null_rates,
                    excise_rate=excise_rate_by_code_coicop.get(poste_coicop),
                )
                dated_func_ht = depenses_ht_postes_function_creator(
                    poste_coicop,
                    tariff=tariff.values[0],
                    imported_share=imported_share.values[0],
                    year_start=year_start,
                    null_rates=null_rates,
                    excise_rate=excise_rate_by_code_coicop.get(poste_coicop),
                )
                dated_func_ht_hd_sd = depenses_ht_hd_sd_postes_function_creator(
                    poste_coicop,
                    tax_rate,
                    tariff=tariff.values[0],
                    imported_share=imported_share.values[0],
                    year_start=year_start,
                    null_rates=null_rates,
                    excise_rate=excise_rate_by_code_coicop.get(poste_coicop),
                )
                dated_function_name = f"formula_{year_start}"

                if poste_coicop not in functions_by_name_by_poste:
                    functions_by_name_by_poste[poste_coicop + "_ht_hd_sd"] = {}
                    functions_by_name_by_poste[poste_coicop + "_ht_hd"] = {}
                    functions_by_name_by_poste[poste_coicop + "_ht"] = {}

                functions_by_name_by_poste[poste_coicop + "_ht_hd_sd"][
                    dated_function_name
                ] = dated_func_ht_hd_sd
                functions_by_name_by_poste[poste_coicop + "_ht_hd"][
                    dated_function_name
                ] = dated_func_ht_hd
                functions_by_name_by_poste[poste_coicop + "_ht"][
                    dated_function_name
                ] = dated_func_ht

            postes_coicop_all = set.union(set(postes_coicop), postes_coicop_all)

    assert {
        key.replace("_ht_hd_sd", "").replace("_ht_hd", "").replace("_ht", "")
        for key in functions_by_name_by_poste
    } == postes_coicop_all

    for poste, functions_by_name in list(functions_by_name_by_poste.items()):
        if poste.endswith("_ht_hd_sd"):
            class_name = "depenses_ht_hd_sd_poste_{}".format(
                slugify(poste.replace("_ht_hd_sd", ""), separator="_")
            )
            definitions_by_name = {
                "definition_period": YEAR,
                "value_type": float,
                "entity": tax_benefit_system.entities_by_singular()["household"],
                "label": f"Dépenses hors taxe et hors douane du poste_{poste} soumis à douane",
            }
        if poste.endswith("_ht_hd"):
            class_name = "depenses_ht_hd_poste_{}".format(
                slugify(poste.replace("_ht_hd", ""), separator="_")
            )
            definitions_by_name = {
                "definition_period": YEAR,
                "value_type": float,
                "entity": tax_benefit_system.entities_by_singular()["household"],
                "label": f"Dépenses hors taxe et hors douane du poste_{poste}",
            }
        if poste.endswith("_ht"):
            class_name = "depenses_ht_poste_{}".format(
                slugify(poste.replace("_ht", ""), separator="_")
            )
            definitions_by_name = {
                "definition_period": YEAR,
                "value_type": float,
                "entity": tax_benefit_system.entities_by_singular()["household"],
                "label": f"Dépenses hors taxe du poste_{poste}",
            }

        definitions_by_name.update(functions_by_name)
        tax_benefit_system.add_variable(
            type(class_name, (Variable,), definitions_by_name)
        )
        del definitions_by_name


def depenses_ht_hd_postes_function_creator(
    poste_coicop,
    tax_rate,
    tariff=None,
    imported_share=None,
    year_start=None,
    null_rates=None,
    excise_rate=None,
):
    """Create a function for the pre-tax pre-customs duties expense of a particular poste COICOP

    :param poste_coicop: Poste COICOP
    :type poste_coicop: str
    :param parameters: Legislation parameters tree
    :type parameters: ParameterNodetax_rate_by_code_coicop
    :param tax_rate: The name of the applied tax rate
    :type tax_rate: str
    :param tariff: The name of the applied tariff
    :type tariff: str
    :param imported_share: The imported part of the good
    :type imported_share: float
    :param year_start: Starting year
    :type year_start: int, optional
    :param null_rates: The values of the tax rates corresponding to exemption, defaults to []
    :type null_rates: list, optional
    :return: pre-tax expense of a particular poste COICOP
    :rtype: function
    """
    # Almost identical to openfisca-france-indirect-taxation eponymous function
    if null_rates is None:
        null_rates = []
    assert tax_rate is not None
    assert imported_share is None or isinstance(imported_share, float), (
        f"imported_share = {imported_share} should be None or a float"
    )

    def func(
        entity,
        period_arg,
        parameters,
        tax_rate=tax_rate,
        tariff=tariff,
        imported_share=imported_share,
    ):
        impots_indirects = parameters(
            period_arg.start
        ).prelevements_obligatoires.impots_indirects
        if (tax_rate is None) or (tax_rate in null_rates):
            tax_rate_ = 0
        else:
            tax_rate_ = impots_indirects.tva[tax_rate]

        depenses_ttc = entity(
            "poste_" + slugify(poste_coicop, separator="_"), period_arg
        )
        depenses_ht = depenses_ttc / (1 + tax_rate_)
        depenses_ht = depenses_ht / (
            1 + excise_rate_over_period(entity, period_arg, parameters, excise_rate)
        )

        if tariff:
            assert imported_share is not None
            tariff_rate = impots_indirects.droits_douane[tariff]
            assert 1 >= tariff_rate >= 0
            # depenses_ht = depenses_ht_hd * (1 - imported_share) + depenses_ht_hd * imported_share * (1 + tariff_rate)
            return depenses_ht / (1 + imported_share * tariff_rate)
        else:
            return depenses_ht

    func.__name__ = f"formula_{year_start}"
    return func


def depenses_ht_hd_sd_postes_function_creator(
    poste_coicop,
    tax_rate,
    tariff=None,
    imported_share=None,
    year_start=None,
    null_rates=None,
    excise_rate=None,
):
    """Create a function for the pre-tax expense of a particular poste COICOP

    :param poste_coicop: Poste COICOP
    :type poste_coicop: str
    :param parameters: Legislation parameters tree
    :type parameters: ParameterNodetax_rate_by_code_coicop
    :param tax_rate: The name of the applied tax rate
    :type tax_rate: str
    :param tariff: The name of the applied tariff
    :type tariff: str
    :param imported_share: The imported part of the good
    :type imported_share: float
    :param year_start: Starting year
    :type year_start: int, optional
    :param null_rates: The values of the tax rates corresponding to exemption, defaults to []
    :type null_rates: list, optional
    :return: pre-tax expense of a particular poste COICOP
    :rtype: function
    """
    # Almost identical to openfisca-france-indirect-taxation eponymous function
    if null_rates is None:
        null_rates = []
    assert tax_rate is not None

    def func(
        entity,
        period_arg,
        parameters,
        tax_rate=tax_rate,
        tariff=tariff,
        imported_share=imported_share,
    ):
        impots_indirects = parameters(
            period_arg.start
        ).prelevements_obligatoires.impots_indirects
        if (tax_rate is None) or (tax_rate in null_rates):
            tax_rate_ = 0
        else:
            tax_rate_ = impots_indirects.tva[tax_rate]

        depenses_ttc = entity(
            "poste_" + slugify(poste_coicop, separator="_"), period_arg
        )
        depenses_ht = depenses_ttc / (1 + tax_rate_)
        depenses_ht = depenses_ht / (
            1 + excise_rate_over_period(entity, period_arg, parameters, excise_rate)
        )

        if tariff:
            assert imported_share is not None
            tariff_rate = impots_indirects.droits_douane[tariff]
            assert 1 >= tariff_rate >= 0
            # depenses_ht_hd_sd = imported_share * depenses_ht_hd = imported_share * depenses_ht / (1 + imported_share * tariff_rate)
            return depenses_ht * imported_share / (1 + imported_share * tariff_rate)
        else:
            return depenses_ht

    func.__name__ = f"formula_{year_start}"
    return func


def depenses_ht_postes_function_creator(
    poste_coicop,
    tariff=None,
    imported_share=None,
    year_start=None,
    null_rates=None,
    excise_rate=None,
):
    """Create a function for the pre-tax expense of a particular poste COICOP

    :param poste_coicop: Poste COICOP
    :type poste_coicop: str
    :param parameters: Legislation parameters tree
    :type parameters: ParameterNodetax_rate_by_code_coicop
    :param year_start: Starting year
    :type year_start: int, optional
    :param null_rates: The values of the tax rates corresponding to exemption, defaults to []
    :type null_rates: list, optional
    :return: pre-tax expense of a particular poste COICOP
    :rtype: function
    """

    if null_rates is None:
        null_rates = []

    def func(
        entity, period_arg, parameters, tariff=tariff, imported_share=imported_share
    ):
        depenses_ht_hd = entity(
            "depenses_ht_hd_poste_" + slugify(poste_coicop, separator="_"), period_arg
        ) * (1 + excise_rate_over_period(entity, period_arg, parameters, excise_rate))

        if tariff:
            assert imported_share is not None
            impots_indirects = parameters(
                period_arg.start
            ).prelevements_obligatoires.impots_indirects
            tariff_rate = impots_indirects.droits_douane[tariff]
            assert 1 >= tariff_rate >= 0
            return depenses_ht_hd * (1 + imported_share * tariff_rate)
        else:
            return depenses_ht_hd

    func.__name__ = f"formula_{year_start}"
    return func


def depenses_ht_categorie_function_creator(postes_coicop, year_start=None):
    if len(postes_coicop) != 0:

        def func(entity, period_arg):
            return sum(
                entity("depenses_ht_poste_" + slugify(poste, separator="_"), period_arg)
                for poste in postes_coicop
            )

        func.__name__ = f"formula_{year_start}"
        return func

    else:  # To deal with Reform emptying some fiscal categories

        def func(entity, period_arg):
            return 0

    func.__name__ = f"formula_{year_start}"
    return func


def depenses_ht_hd_sd_categorie_function_creator(postes_coicop, year_start=None):
    if len(postes_coicop) != 0:

        def func(entity, period_arg):
            return sum(
                entity(
                    "depenses_ht_hd_sd_poste_" + slugify(poste, separator="_"),
                    period_arg,
                )
                for poste in postes_coicop
            )

        func.__name__ = f"formula_{year_start}"
        return func

    else:  # To deal with Reform emptying some fiscal categories

        def func(entity, period_arg):
            return 0

    func.__name__ = f"formula_{year_start}"
    return func


def generate_fiscal_base_variables(
    tax_benefit_system, tax_name, tax_rate_by_code_coicop, null_rates=None
):
    if null_rates is None:
        null_rates = []
    reference_rates = sorted(tax_rate_by_code_coicop[tax_name].unique())
    for tax_rate in reference_rates:
        functions_by_name = {}
        year_stop_by_year_start = {GLOBAL_YEAR_START: GLOBAL_YEAR_STOP}

        for year_start, year_stop in year_stop_by_year_start.items():
            filter_expression = f"({tax_name} == @tax_rate)"
            postes_coicop = sorted(
                tax_rate_by_code_coicop.query(filter_expression)["code_coicop"].astype(
                    str
                )
            )

            log.debug(
                f"Creating fiscal category {tax_name} - {tax_rate} (starting in {year_start} and ending in {year_stop}) aggregate expenses with the following products {postes_coicop}"
            )

            dated_func = depenses_ht_categorie_function_creator(
                postes_coicop,
                year_start=year_start,
            )
            dated_function_name = f"formula_{year_start}"
            functions_by_name[dated_function_name] = dated_func

        class_name = f"depenses_ht_{tax_name}_{tax_rate}"
        definitions_by_name = {
            "value_type": float,
            "entity": tax_benefit_system.entities_by_singular()["household"],
            "label": f"Dépenses hors taxes {tax_name} - {tax_rate}",
            "definition_period": YEAR,
        }
        definitions_by_name.update(functions_by_name)
        tax_benefit_system.add_variable(
            type(class_name, (Variable,), definitions_by_name)
        )

        del definitions_by_name, functions_by_name


def generate_tariff_base_variables(
    tax_benefit_system, tariff_name, tax_rate_by_code_coicop, null_rates=None
):
    if null_rates is None:
        null_rates = []
    reference_rates = sorted(tax_rate_by_code_coicop[tariff_name].unique())
    for tariff_rate in reference_rates:
        functions_by_name = {}
        year_stop_by_year_start = {GLOBAL_YEAR_START: GLOBAL_YEAR_STOP}

        for year_start, year_stop in year_stop_by_year_start.items():
            filter_expression = f"({tariff_name} == @tariff_rate)"
            postes_coicop = sorted(
                tax_rate_by_code_coicop.query(filter_expression)["code_coicop"].astype(
                    str
                )
            )

            log.debug(
                f"Creating tariff category {tariff_name} - {tariff_rate} (starting in {year_start} and ending in {year_stop}) aggregate expenses with the following products {postes_coicop}"
            )

            dated_func = depenses_ht_hd_sd_categorie_function_creator(
                postes_coicop,
                year_start=year_start,
            )
            dated_function_name = f"formula_{year_start}"
            functions_by_name[dated_function_name] = dated_func

        class_name = f"depenses_ht_hd_sd_{tariff_name}_{tariff_rate}"
        definitions_by_name = {
            "value_type": float,
            "entity": tax_benefit_system.entities_by_singular()["household"],
            "label": f"Dépenses hors taxes hors douane {tariff_name} - {tariff_rate}",
            "definition_period": YEAR,
        }
        definitions_by_name.update(functions_by_name)
        tax_benefit_system.add_variable(
            type(class_name, (Variable,), definitions_by_name)
        )

        del definitions_by_name, functions_by_name


def create_tax_formula(tax_name, tax_rate):
    def func(entity, period_arg, parameters):
        pre_tax_expenses = entity(f"depenses_ht_{tax_name}_{tax_rate}", period_arg)
        rate = parameters(period_arg).prelevements_obligatoires.impots_indirects.tva[
            tax_rate
        ]
        return pre_tax_expenses * rate

    func.__name__ = f"formula_{GLOBAL_YEAR_START}"
    return func


def create_tariff_formula(tariff_name, tariff_rate):
    def func(entity, period_arg, parameters):
        pre_tax_expenses = entity(
            f"depenses_ht_hd_sd_{tariff_name}_{tariff_rate}", period_arg
        )
        rate = parameters(period_arg).prelevements_obligatoires.impots_indirects[
            tariff_name
        ][tariff_rate]
        return pre_tax_expenses * rate

    func.__name__ = f"formula_{GLOBAL_YEAR_START}"
    return func


def generate_ad_valorem_tax_variables(
    tax_benefit_system, tax_name, tax_rate_by_code_coicop, null_rates=None
):
    if null_rates is None:
        null_rates = []
    reference_rates = sorted(tax_rate_by_code_coicop[tax_name].unique())
    ad_valorem_tax_components = []
    for tax_rate in reference_rates:
        if tax_rate in null_rates:
            continue

        log.debug(f"Creating tax amount {tax_name} - {tax_rate}")

        class_name = f"{tax_name}_{tax_rate}"

        definitions_by_name = {
            "value_type": float,
            "entity": tax_benefit_system.entities_by_singular()["household"],
            "label": f"{tax_name} - {tax_rate}",
            "definition_period": YEAR,
        }

        definitions_by_name.update({"formula": create_tax_formula(tax_name, tax_rate)})
        tax_benefit_system.add_variable(
            type(class_name, (Variable,), definitions_by_name)
        )

        ad_valorem_tax_components += [class_name]

    class_name = tax_name

    def ad_valorem_tax_total_func(entity, period_arg):
        return sum(
            entity(class_name, period_arg) for class_name in ad_valorem_tax_components
        )

    ad_valorem_tax_total_func.__name__ = f"formula_{GLOBAL_YEAR_START}"
    definitions_by_name = {
        "value_type": float,
        "entity": tax_benefit_system.entities_by_singular()["household"],
        "label": f"{tax_name} - total",
        "definition_period": YEAR,
    }
    definitions_by_name.update(
        {ad_valorem_tax_total_func.__name__: ad_valorem_tax_total_func}
    )

    tax_benefit_system.add_variable(type(class_name, (Variable,), definitions_by_name))


def generate_tariff_variables(
    tax_benefit_system, tariff_name, tax_rate_by_code_coicop, null_rates=None
):
    if null_rates is None:
        null_rates = []
    reference_rates = sorted(tax_rate_by_code_coicop[tariff_name].unique())
    tariff_components = []
    for tariff_rate in reference_rates:
        if tariff_rate in null_rates:
            continue

        log.debug(f"Creating tariff amount {tariff_name} - {tariff_rate}")

        class_name = f"{tariff_name}_{tariff_rate}"

        definitions_by_name = {
            "value_type": float,
            "entity": tax_benefit_system.entities_by_singular()["household"],
            "label": f"{tariff_name} - {tariff_rate}",
            "definition_period": YEAR,
        }

        definitions_by_name.update(
            {"formula": create_tariff_formula(tariff_name, tariff_rate)}
        )
        tax_benefit_system.add_variable(
            type(class_name, (Variable,), definitions_by_name)
        )

        tariff_components += [class_name]

    class_name = tariff_name

    def tariff_total_func(entity, period_arg):
        return sum(entity(class_name, period_arg) for class_name in tariff_components)

    tariff_total_func.__name__ = f"formula_{GLOBAL_YEAR_START}"
    definitions_by_name = {
        "value_type": float,
        "entity": tax_benefit_system.entities_by_singular()["household"],
        "label": f"{tariff_name} - total",
        "definition_period": YEAR,
    }
    definitions_by_name.update({tariff_total_func.__name__: tariff_total_func})

    tax_benefit_system.add_variable(type(class_name, (Variable,), definitions_by_name))


# Accises (droits d'accises, taxes spécifiques, ISCP) : taux ad valorem par produit


def excise_rate_at_instant(parameters_at_instant, parameter_path):
    """Taux d'accise lu sous ``prelevements_obligatoires.impots_indirects``.

    ``parameter_path`` est un chemin pointé relatif à ce nœud (par exemple
    ``droits_accises.tabacs`` ou ``iscp.tabacs``). Renvoie ``None`` si le paramètre
    n'a pas de valeur à cette date (taux postérieur à la période simulée).
    """
    node = parameters_at_instant.prelevements_obligatoires.impots_indirects
    try:
        for key in parameter_path.split("."):
            node = node[key]
    except ParameterNotFoundError:
        return None
    return node


@dataclass(frozen=True)
class ExciseRate:
    """Taux d'accise d'un poste issu d'une surcharge (voir ``excise_overrides/``).

    Soit ``parameter`` (chemin sous ``prelevements_obligatoires.impots_indirects`` du
    paquet pays), soit ``rate`` (taux littéral, sourcé dans la surcharge). Avant
    ``date_effet`` (``AAAA-MM-JJ``), l'accise du poste vaut 0. ``scale`` et ``offset``
    combinent linéairement un ``parameter`` qui varie dans le temps avec une part fixe
    (poste mixte pondéré par des parts de dépense, décision Q257 a : valeur appliquée =
    ``scale * parametre + offset``, sans effet sur un taux littéral ``rate``).
    """

    parameter: str | None = None
    rate: float | None = None
    date_effet: str | None = None
    scale: float = 1.0
    offset: float = 0.0

    def __post_init__(self):
        assert (self.parameter is None) != (self.rate is None), (
            "ExciseRate : un paramètre ou un taux, pas les deux"
        )

    def __str__(self):
        if self.parameter is not None:
            text = self.parameter
            if self.scale != 1.0 or self.offset != 0.0:
                text = f"{self.scale} * {text} + {self.offset}"
        else:
            text = f"taux {self.rate}"
        return text + (f" depuis le {self.date_effet}" if self.date_effet else "")

    def at_instant(self, parameters_at_instant, instant):
        if self.date_effet is not None and str(instant) < self.date_effet:
            return 0.0
        if self.rate is not None:
            return self.rate
        value = excise_rate_at_instant(parameters_at_instant, self.parameter)
        if value is None:
            return None
        return value * self.scale + self.offset

    def change_dates(self, parameters_root):
        """Dates (``AAAA-MM-JJ``) où le taux peut changer : date d'effet et dates du paramètre."""
        dates = {self.date_effet} if self.date_effet else set()
        if self.parameter is None or parameters_root is None:
            return dates
        return dates | parameter_change_dates(parameters_root, self.parameter)

    def average_over_period(self, parameters, period, parameters_root=None):
        """Taux moyen pondéré par jours sur ``period`` (prorata temporis, Q258 a).

        Un taux entré en vigueur en cours d'année ne compte que pour ses jours
        d'application ; les jours sans valeur (avant l'entrée en vigueur) comptent
        pour 0. Renvoie ``None`` si le taux n'a de valeur à aucun jour de la période.
        ``parameters`` donne les paramètres à un instant ; ``parameters_root`` (nœud
        racine des paramètres) fournit les dates de changement du paramètre.
        """
        start, stop = period.start.date, period.stop.date
        boundaries = sorted(
            {start}
            | {
                date
                for date in (
                    periods.instant(text).date
                    for text in self.change_dates(parameters_root)
                )
                if start < date <= stop
            }
        )
        total_days = (stop - start).days + 1
        weighted, found = 0.0, False
        for begin, end in zip(
            boundaries, [*boundaries[1:], stop.add(days=1)], strict=True
        ):
            instant = periods.instant(begin.isoformat())
            rate = self.at_instant(parameters(instant), instant)
            if rate is None:
                continue
            found = True
            weighted += rate * (end - begin).days
        return weighted / total_days if found else None


def parameter_change_dates(parameters_root, parameter_path):
    """Dates de valeur du paramètre ``parameter_path`` (vide s'il est introuvable)."""
    node = parameters_root.prelevements_obligatoires.impots_indirects
    try:
        for key in parameter_path.split("."):
            node = node.children[key]
    except (AttributeError, KeyError):
        return set()
    return {value.instant_str for value in getattr(node, "values_list", [])}


def excise_rate_over_period(entity, period_arg, parameters, excise_rate):
    """Taux d'accise moyen de la période (prorata temporis, Q258 a), 0 sans accise.

    ``excise_rate`` : ``None`` (poste sans accise), chemin de paramètre (``str``) ou
    ``ExciseRate``. Un taux sans valeur sur la période vaut 0, comme dans
    ``excise_poste_function_creator``.
    """
    if excise_rate is None:
        return 0
    if isinstance(excise_rate, str):
        excise_rate = ExciseRate(parameter=excise_rate)
    rate = excise_rate.average_over_period(
        parameters, period_arg, entity.simulation.tax_benefit_system.parameters
    )
    return 0 if rate is None else rate


def excise_poste_function_creator(poste_coicop, parameter_path):
    """Accise d'un poste : ``depenses_ht * t / (1 + t)``.

    Les dépenses hors TVA (``depenses_ht_poste_*``) incluent l'accise, assise sur le
    prix hors TVA : ``depenses_ht = base * (1 + t)``, d'où l'accise ``base * t``.
    ``parameter_path`` est un chemin de paramètre (``str``) ou un ``ExciseRate``.
    ``t`` est le taux moyen de la période, pondéré par jours (prorata temporis,
    décision Q258 a) : une taxe entrée en vigueur en cours d'année compte au prorata.
    """
    variable_name = "depenses_ht_poste_" + slugify(poste_coicop, separator="_")
    if isinstance(parameter_path, str):
        parameter_path = ExciseRate(parameter=parameter_path)

    def func(entity, period_arg, parameters):
        depenses_ht = entity(variable_name, period_arg)
        parameters_root = entity.simulation.tax_benefit_system.parameters
        rate = parameter_path.average_over_period(
            parameters, period_arg, parameters_root
        )
        if rate is None:
            log.warning(
                f"Accise {parameter_path} sans valeur en {period_arg} : "
                f"0 pour le poste {poste_coicop}"
            )
            return depenses_ht * 0
        assert rate >= 0, f"Taux d'accise {parameter_path} négatif : {rate}"
        return depenses_ht * rate / (1 + rate)

    func.__name__ = "formula"
    return func


def generate_excise_variables(
    tax_benefit_system, excise_parameter_by_code_coicop, tax_name="droits_accises"
):
    """Crée ``<tax_name>_poste_<code>`` pour chaque poste taxé et leur total ``<tax_name>``.

    :param dict excise_parameter_by_code_coicop: code COICOP dédoublonné -> chemin du taux
        sous ``prelevements_obligatoires.impots_indirects`` du système pays.
    """
    household = tax_benefit_system.entities_by_singular()["household"]
    components = []
    for poste_coicop, parameter_path in sorted(excise_parameter_by_code_coicop.items()):
        class_name = "{}_poste_{}".format(
            tax_name, slugify(poste_coicop, separator="_")
        )
        log.debug(f"Creating excise {class_name} ({parameter_path})")
        tax_benefit_system.add_variable(
            type(
                class_name,
                (Variable,),
                {
                    "value_type": float,
                    "entity": household,
                    "label": f"{tax_name} du poste {poste_coicop} ({parameter_path})",
                    "definition_period": YEAR,
                    "formula": excise_poste_function_creator(
                        poste_coicop, parameter_path
                    ),
                },
            )
        )
        components.append(class_name)

    def total(entity, period_arg):
        if not components:
            return entity.empty_array()
        return sum(entity(name, period_arg) for name in components)

    total.__name__ = "formula"
    tax_benefit_system.add_variable(
        type(
            tax_name,
            (Variable,),
            {
                "value_type": float,
                "entity": household,
                "label": f"{tax_name} - total",
                "definition_period": YEAR,
                "formula": total,
            },
        )
    )
    return components
