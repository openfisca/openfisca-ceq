import warnings

import numpy as np
from openfisca_core.model_api import *
from openfisca_survey_manager.policy.statshelpers import mark_weighted_percentiles

from openfisca_ceq.entities import *

DECILE_DOCUMENTATION = """
Décile (1 à 10) du revenu par tête du ménage : revenu du ménage divisé par
``number_of_people_per_household``, classé avec la pondération
``household_weight * number_of_people_per_household`` (pondération individuelle).

Dépendances : ``household_weight`` et ``number_of_people_per_household`` ne sont pas
définies par le cœur ; elles doivent être fournies par le paquet pays ou l'étude.

Vaut 0 pour tous les ménages si la population compte moins de ménages que de déciles.
"""


class decile_disposable_income_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Decile of disposable income per capita"
    documentation = DECILE_DOCUMENTATION

    def formula(household, period):
        return compute_decile_income_per_capita(
            income="disposable_income", household=household, period=period
        )


class decile_market_income_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Decile of market income per capita"
    documentation = DECILE_DOCUMENTATION

    def formula(household, period):
        return compute_decile_income_per_capita(
            income="market_income", household=household, period=period
        )


class decile_consumable_income_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Decile of consumable income per capita"
    documentation = DECILE_DOCUMENTATION

    def formula(household, period):
        return compute_decile_income_per_capita(
            income="consumable_income", household=household, period=period
        )


class decile_final_income_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Decile of final income per capita"
    documentation = DECILE_DOCUMENTATION

    def formula(household, period):
        return compute_decile_income_per_capita(
            income="final_income",
            household=household,
            period=period,
        )


class decile_gross_income_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Decile of gross income per capita"
    documentation = DECILE_DOCUMENTATION

    def formula(household, period):
        return compute_decile_income_per_capita(
            income="gross_income",
            household=household,
            period=period,
        )


class decile_market_income_plus_pensions_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Decile of market income plus pensions per capita"
    documentation = DECILE_DOCUMENTATION

    def formula(household, period):
        return compute_decile_income_per_capita(
            income="market_income_plus_pensions",
            household=household,
            period=period,
        )


class decile_survey_income_per_capita(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = (
        "Deprecated: alias of decile_market_income_plus_pensions_per_capita"
        " (to be removed in 3.0)"
    )
    documentation = (
        "Alias déprécié de ``decile_market_income_plus_pensions_per_capita`` "
        "(la variable ``survey_income`` a quitté le cœur à la scission 2.0). "
        "Sera retiré en 3.0.\n" + DECILE_DOCUMENTATION
    )

    def formula(household, period):
        warnings.warn(
            "decile_survey_income_per_capita is deprecated and will be removed in 3.0; "
            "use decile_market_income_plus_pensions_per_capita instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return household("decile_market_income_plus_pensions_per_capita", period)


# Helper


def compute_decile_income_per_capita(income, household, period):
    income = household(income, period)
    number_of_people_per_household = household("number_of_people_per_household", period)
    weights = household("household_weight", period) * household(
        "number_of_people_per_household", period
    )
    labels = np.arange(1, 11)
    # Sans ``return_quantiles`` : avec moins d'observations que de déciles,
    # ``mark_weighted_percentiles`` renvoie un tableau nul seul (pas de tuple).
    return mark_weighted_percentiles(
        income / number_of_people_per_household,
        labels,
        weights,
        method=2,
    )
