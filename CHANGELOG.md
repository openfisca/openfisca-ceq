# Changelog

## 3.3.0 - Douane assise sur la valeur hors accise

* Les dépenses hors taxes et hors douane (`depenses_ht_hd_poste_*`, `depenses_ht_hd_sd_poste_*`) retirent
  l'accise du poste avant la douane : l'accise est assise sur la valeur en douane majorée des droits d'entrée,
  hors TVA (directive n° 03/2009/CM/UEMOA, art. 4). Chaîne : TTC = v × (1 + s × d) × (1 + t) × (1 + TVA).
  Avant, la valeur en douane incluait l'accise, et la douane des produits importés taxés était surestimée
  (openfisca/openfisca-ceq-afrique-ouest#61, lacune 5). `depenses_ht_poste_*`, la TVA et l'accise ne changent
  pas ; seuls la douane et les montants hors douane baissent, sur les postes soumis à accise.
* `generate_depenses_ht_postes_variables` accepte `excise_rate_by_code_coicop` (même dictionnaire que
  `generate_excise_variables`) ; sans lui, comportement inchangé. Nouvelle fonction `excise_rate_over_period`.

## 3.2.1 - Numérotation unique des postes `<code>_item_<k>`

* `build_label_by_code_coicop` numérote les produits une seule fois, sur toutes les lignes de la nomenclature
  (tri stable, ordre du fichier), avant le filtre (`filter_expression`) et le retrait des lignes incomplètes.
  Avant, données (toutes les lignes), variables (non durables) et taux (non durables à taux renseignés) étaient
  numérotés séparément avec un tri non stable : un produit pouvait recevoir le poste, donc le taux de TVA, d'un
  autre (openfisca/openfisca-ceq-afrique-ouest#78). Les noms de postes
  changent pour les codes COICOP portés par plusieurs produits. Nouvelle fonction `number_consumption_items`.
  Les surcharges d'accise par produit (`excise_overrides`, 3.2.0) repèrent déjà chaque produit par son code et
  son libellé (`matching_codes` ignore le suffixe `_item_<k>`) : elles continuent de viser le bon produit après
  ce correctif, vérifié par `test_aucune_surcharge_orpheline`.

## 3.2.0 - Surcharges d'accise par produit (décision Q252 b)

* Nouveau module `openfisca_ceq.tools.indirect_taxation.excise_overrides` : un fichier
  `<pays>.csv` par pays (Sénégal, Mali, Côte d'Ivoire), une ligne par produit (code et libellé
  de la nomenclature, accise, date d'effet, texte, article, source), prioritaire sur la colonne
  d'accise de la nomenclature. Valeurs : chemin de paramètre du paquet pays, taux littéral daté,
  `exonere` ou `lacune` (nomenclature conservée, signalée).
* `generate_excise_variables` accepte un `ExciseRate` (paramètre ou taux littéral, date d'effet)
  à côté d'un chemin de paramètre.
* Prorata temporis (décision Q258 a) : le taux d'accise d'un poste est le taux moyen de la
  période, pondéré par jours (dates du paramètre et `date_effet` de la surcharge). Une taxe
  entrée en vigueur en cours d'année (bouillons au Sénégal, 11/07/2021 ; boissons en Côte
  d'Ivoire, 2018) compte au prorata au lieu de valoir 0.
* Sénégal, « Huiles vegetales » : accise nulle (`exonere`), le poste étant supposé n'être que de
  l'huile d'arachide, exclue de l'accise de 10 % sur les autres corps gras (décision Q321 a).
* `orphan_excise_overrides` liste les surcharges qui ne trouvent plus leur produit (code et
  libellé) ; le test `test_aucune_surcharge_orpheline` l'exige vide pour chaque pays, d'après la
  seule nomenclature `Produits_<CODE>.xlsx` (sauté si la configuration est absente, donc en CI).
* Mali, « Boissons alcoolisees et tabac » : taux pondéré par les parts de dépense alcool / tabac
  (décision Q257 a), calculées sur l'EHCVM Sénégal 2021 faute d'enquête malienne qui sépare les
  deux postes (40,2195 % / 59,7805 %, pondérées par les poids ménages). `ExciseRate` accepte
  `scale`/`offset` pour combiner linéairement un paramètre qui varie dans le temps avec une
  part fixe ; la colonne `accise` des surcharges reconnaît la syntaxe
  `<part_variable>*<paramètre>+<part_fixe>` (`0.597805*iscp.tabacs+0.201098`, soit 39,24 % avant
  le 30/09/2022 et 42,23 % depuis).
  `country_tax_rate_by_code_coicop` isole la lecture de la nomenclature.
* Ordre de lecture documenté dans `docs/indirect-taxation.md`, section « Accises ».

## 3.1.0 - Accises ad valorem par produit (décision Q220 a)

* Nouveau générateur `generate_excise_variables` : pour chaque poste taxé, `droits_accises_poste_<code>`
  = `depenses_ht_poste_<code>` × t / (1 + t) (accise comprise dans le prix hors TVA), et leur total
  `droits_accises`. Un taux sans valeur à la date simulée donne 0, avec un avertissement.
* `add_coicop_item_to_tax_benefit_system` lit la colonne d'accise de la nomenclature
  (`excise_by_country` : `taxes_specifiques` au Sénégal, `iscp` au Mali, `excise tax` en Côte d'Ivoire)
  et relie chaque catégorie au taux du paquet pays (`prelevements_obligatoires.impots_indirects`).
  Les catégories sans taux légal ad valorem (`excise_categories_without_rate_by_country`) sont
  signalées et non calculées. `excise_taxes` reste sans formule dans le cœur : l'étude la relie à
  `droits_accises`.

## 3.0.2 - Dossier de configuration d'OpenFisca-Data-Manager 7.8

* `consumption_items_nomenclature` lit `raw_data.ini` dans le dossier de configuration selon l'ordre
  d'OpenFisca-Data-Manager 7.8 : `$OPENFISCA_DATA_MANAGER_CONFIG_DIR`, puis
  `$XDG_CONFIG_HOME/openfisca-data-manager`, puis l'ancien `openfisca-survey-manager` en repli (avec un
  `DeprecationWarning`). Nouveau module `openfisca_ceq.tools.config_directory`.

## 3.0.1 - Liste des impôts indirects sans effet de bord

* `add_coicop_item_to_tax_benefit_system` travaille sur une copie de `indirect_tax_by_country[country]` :
  l'ajout de `part_importation` ne modifie plus la liste du module à chaque appel, et `fillna` est défini
  même sans droits de douane (signalé dans openfisca/openfisca-ceq-afrique-ouest#3, point 9).

## 3.0.0 - OpenFisca-Policy remplace OpenFisca-Survey-Manager

* **Breaking (dépendances)** : `OpenFisca-Survey-Manager >=6.7,<7` devient `OpenFisca-Policy >=7.0,<8`
  (qui apporte OpenFisca-Data-Manager). Imports réécrits par `migrate-imports` :
  `openfisca_survey_manager.policy.statshelpers` → `openfisca_policy.statshelpers`,
  `openfisca_survey_manager.coicop` → `openfisca_policy.coicop`. Aucune API d'openfisca-ceq ne change.
* Les dépôts pays qui importent encore `openfisca_survey_manager` doivent le déclarer eux-mêmes ou migrer.

## 2.2.0 - Statistiques sur tableaux

* Nouveau module `openfisca_ceq.tools.statistics` : fonctions pures sur tableaux, sans
  scénario ni système socio-fiscal — `per_capita`, `person_weights`, `weighted_mean`,
  `gini`, `bottom_share`, `top_share`, `headcount`, `decile_labels`, `decile_table`,
  `incidence_by_group`, `concentration_shares`, `concentration_coefficient`,
  `inequality_table`. Aucune n'arrondit.
* Elles reprennent à 1e-12 en relatif les calculs des dépôts pays (`weighted_gini`, moyennes,
  taux de pauvreté et tableau par décile de ceq-tunisie ; Gini, parts du bas et du haut,
  incidence et parts de concentration d'openfisca-ceq-afrique-ouest, sans leurs arrondis) et la
  formule des variables `decile_*_per_capita` : tests `openfisca_ceq/tests/test_tools_statistics.py`
  (références gelées ou appelées dans openfisca-survey-manager). `concentration_coefficient` est
  nouveau : testé par ses propriétés (égal au Gini classé par lui-même, nul pour un forfait par
  tête, opposé du Gini en classement inversé).

## 2.1.0 - Déciles : alias déprécié et dépendances documentées

* `decile_survey_income_per_capita` devient un alias déprécié de
  `decile_market_income_plus_pensions_per_capita` (il calculait déjà sur
  `market_income_plus_pensions`) : il émet un `DeprecationWarning` et sera retiré en 3.0.
  Migrer vers `decile_market_income_plus_pensions_per_capita`.
* Documentation des dépendances des déciles : `household_weight` et
  `number_of_people_per_household` doivent être fournies par le pays ou l'étude
  (`documentation` des variables `decile_*_per_capita` et section de `docs/usage.md`).

## 2.0.2 - Déciles et tests du cœur

* Correction : les variables `decile_*_per_capita` levaient `ValueError` (dépaquetage)
  quand la population comptait moins de ménages que de déciles ; elles valent désormais 0
  dans ce cas. Les sept déciles passent tous par `compute_decile_income_per_capita`.
* Tests sans données (pytest, collectés par `openfisca test`) des déciles par tête
  (rang, pondération, effet de la taille du ménage) et de la valorisation des coûts
  unitaires d'éducation (`add_ceq_education_unit_cost`).
* Documentation de l'écart de `gross_income` entre le manuel CEQ et les do-files
  Banque mondiale pour la Tunisie (#80).

## 2.0.1 - Dépendances

* Autorise OpenFisca-Core 45 et 46 (`<47`) et exige OpenFisca-Survey-Manager ≥ 6.7.0
  (qui accepte Core 46 et pyarrow récent). Débloque les mises à jour de sécurité
  (pytest 9, pyarrow ≥ 23.0.1) des paquets pays. Verrou rafraîchi.

## 2.0.0 - Scission cœur / études (BREAKING)

Séparation du cœur réutilisable et des études pays Afrique de l'Ouest. Les études
(Sénégal, Mali, Côte d'Ivoire) migrent vers le paquet `openfisca-ceq-afrique-ouest`.
`openfisca-ceq` ne contient plus que le cœur réutilisable.

* **Breaking** : `add_ceq_framework` est désormais **agnostique du pays**. Signature
  keyword-only : `add_ceq_framework(tbs, *, harmonized_income_mapping=None,
  custom_variables=None, extra_variables=None, education_unit_cost=None)`. Les données
  propres à une étude (mapping harmonisé, variables custom, variables d'enquête, coûts
  unitaires) sont **injectées** par l'appelant, plus importées au chargement du module.
* **Breaking** : `add_ceq_education_unit_cost(tbs, unit_cost_by_category)` prend un dict
  `{catégorie: coût}` au lieu d'un `legislation_country`.
* **Breaking** : suppression du cœur de la réforme `ceq`, des variables d'enquête
  concrètes (`cadre`, `categorie_cgu`, `labor_type`, `secteur_*`, `survey_income`,
  `hh_id`, …), de `labor_type_by_index`, et des modules études `tools/survey_scenario.py`,
  `tools/data/`, `tools/data_ceq_correspondence.py`, `tools/results/`, des notebooks,
  des tests dépendants des données pays, et des assets `unit_cost_*`. Tout cela vit
  désormais dans `openfisca-ceq-afrique-ouest`.
* **Breaking** : le générateur de taxes indirectes n'a plus de table pays codée en dur.
  La correspondance pays -> code est lue depuis l'option `country_codes` de la section
  `[ceq]` de `raw_data.ini` (format `senegal:SEN,mali:MLI,cote_d_ivoire:CIV`) ; un code
  manquant lève une erreur explicite.
* **Conservé** : entités, les 72 variables de concepts CEQ (`variables/`), le framework
  de complétion générique, le générateur de taxes indirectes, `tests/formulas`.
* **Bugfix** (porté de 819eae5) : `add_ceq_education_unit_cost` liait mal les variables
  lues à l'expression numexpr (KeyError) ; corrigé via un `local_dict` explicite.
* **Breaking** : retrait du générateur de *comparaison multi-pays* (`build_comparison_table`,
  `build_comparison_spreadsheet`) et des assets `assets/merged*` + `documentation/`
  `multi_country_comparison.md` — ils vivent dans `openfisca-ceq-afrique-ouest`. Le cœur
  conserve le générateur **générique mono-pays** de nomenclature (`build_label_by_code_coicop`,
  `build_complete_label_coicop_data_frame`, `build_tax_rate_by_code_coicop`).
* **Dépendances élaguées** : retrait de `matplotlib`, `scipy`, `xlrd` (runtime) et
  `papermill` (dev) après le départ des études, puis de `xlwt`/`xlsxwriter` après le retrait
  du générateur de comparaison (écriture `.xls`/`.xlsx`). Ajout d'`openpyxl` (lecture des
  fichiers `Produits_*.xlsx` par le générateur générique). Conservés :
  `OpenFisca-Survey-Manager`, `OpenFisca-Core`, `python-slugify`.
* **README** réécrit : cœur générique 2.0, renvoi vers `openfisca-ceq-afrique-ouest` et
  `ceq-tunisie`.
* **Bugfix (signe)** : `health_net_transfers` retranchait à tort `health_in_patient` et
  `health_out_patient`. Le manuel CEQ (Lustig, Handbook 2022) définit le revenu final comme
  ajoutant la valeur monétisée des transferts en nature de santé (au coût moyen de l'État) et
  ne retranchant que les co-paiements / frais d'usager : les prestations hospitalières et
  ambulatoires s'**additionnent** désormais ; seul `health_copay_fees` se retranche. Impact :
  `final_income` plus élevé quand il y a des soins in/out-patient.
* **Tests** : nouveaux tests YAML du cœur, sans données pays — échelle complète des concepts
  de revenu (identités yc/yf), agrégateurs de composantes, signe de `health_net_transfers`,
  agrégation personne→ménage, cas nul.
* **Non impacté** : `ceq-tunisie`, qui ne consomme que `CountryTaxBenefitSystem`.

## 1.0.4 - [#81](https://github.com/openfisca/openfisca-ceq/pull/81) - Finalize packaging migration to pyproject.toml

* **Technical improvement**: Complete the packaging migration started in 1.0.0 (follow-up to [#79](https://github.com/openfisca/openfisca-ceq/pull/79))
  - Remove `MANIFEST.in` (catch-all `recursive-include * *`); package data is now declared explicitly in `pyproject.toml` via `[tool.setuptools.package-data]` (`assets/`, `variables/`, `tests/formulas/`)
  - Restrict package discovery to `openfisca_ceq*` (`[tool.setuptools.packages.find]`), aligning with OpenFisca-Tunisia conventions
  - Add `Issues` and `Changelog` project URLs
* **Bugfix**: Fix the PyPI deploy job failure that prevented 1.0.3 from being published
  - Add `twine >=6.0.0` to the `dev` extra and lock it in `uv.lock`, so the deploy job's `uv pip install twine` no longer upgrades `packaging` on the fly in the synced environment (which broke `twine upload` with `ImportError: cannot import name 'errors' from 'packaging'`)

## 1.0.3 - [#79](https://github.com/openfisca/openfisca-ceq/pull/79) - Python 3.12 compatibility

* **Bugfix**: Fix `AttributeError: module 'pkgutil' has no attribute 'ImpImporter'` at import time on Python >= 3.12 (fixes [#78](https://github.com/openfisca/openfisca-ceq/issues/78))
  - Replace `pkg_resources` with `importlib.resources` in `openfisca_ceq/tools/tax_benefit_system_ceq_completion.py` and `openfisca_ceq/tools/indirect_taxation/consumption_items_nomenclature.py`
  - Remove the `setuptools<66` runtime dependency (no longer needed)
  - Relax the `yamllint` dev dependency pin (`<1.27` -> `<2`) so dev environments no longer pull `setuptools 65.7.0`, whose `pkg_resources` breaks on Python 3.12
  - Regenerate `uv.lock` (`setuptools` is no longer locked)

## 1.0.2 - [#76](https://github.com/openfisca/openfisca-ceq/pull/76) - Bugfix release

* **Bugfix**: Documentation and deployment improvements
  - Add PyPI deployment configuration guide
  - Add verbose flag to twine upload for better error diagnostics
  - Improve troubleshooting documentation

## 1.0.1 - Bugfix release

* **Bugfix**: Fix deploy job in GitHub Actions workflow
  - Create virtual environment before installing twine in deploy job
  - Fixes error: "No virtual environment found" during PyPI deployment

## 1.0.0 - Migration to modern Python tooling

* **Major change**: Complete migration to modern Python packaging and tooling.
* **Breaking changes**:
  - **Python 3.11 minimum required** (previously Python 3.7+)
  - Removed `setup.py` and `setup.cfg` in favor of `pyproject.toml`
  - Replaced `flake8` and `autopep8` with `ruff` for linting and formatting
  - Replaced `pip` with `uv` for all package management operations
  - Removed CircleCI in favor of GitHub Actions
* **Technical improvements**:
  - Modern Python packaging with `pyproject.toml` (PEP 517/518)
  - Faster dependency management with `uv`
  - Improved code quality checks with `ruff`
  - Streamlined CI/CD with GitHub Actions
  - Automatic PyPI deployment on master branch
  - Automatic git tag creation on releases
* **Documentation**:
  - Updated installation instructions to use `uv`
  - Updated README with new tooling information
* **Migration guide**:
  - **Python 3.11 or higher is now required** (upgrade from Python 3.7-3.10 if needed)
  - Users should install `uv` before installing this package
  - Developers should use `make install` which uses `uv sync`
  - All CI/CD now runs on GitHub Actions

## 0.4.1 - [#59](https://github.com/openfisca-ceq/pull/59)

* Technical improvement.
* Details:
  - Fix deps

## 0.4.0 - [#43](https://github.com/openfisca-ceq/pull/43)

* Technical improvement.
* Impacted periods: all.
* Details:
  - Add education unit cost by country

## 0.3.1 - [#41](https://github.com/openfisca-ceq/pull/41)

- Many changes

## 0.2.5 - [#30](https://github.com/openfisca-ceq/pull/30)

* Minor change.
  - Remove CEQ framework test with openfisca-cote-d-ivoire

## 0.2.4 - [#16](https://github.com/openfisca-ceq/pull/16)

* Minor change.
  - Remove CEQ framework test with openfisca-cote-d-ivoire

## 0.2.3 - [#12](https://github.com/openfisca-ceq/pull/12)

* Minor change.
  - Fix test

## 0.2.2 - [#11](https://github.com/openfisca-ceq/pull/11)

* Minor change.
  - Fix module discovery

## 0.2.1 - [#10](https://github.com/openfisca-ceq/pull/10)

* Minor change.
  - Fix dependency

## 0.2.0 - [#X](https://github.com/openfisca-ceq/pull/X)

* Minor change.
  - Clean obsolete boiler-plate
  - Create `add_ceq_framework`

## 0.1.2 - [#3](https://github.com/openfisca-ceq/pull/3)

* Minor change.
  - Clean unnecessary comments
  - Reoganize test folders

## 0.1.1 - [#2](https://github.com/openfisca-ceq/pull/2)

* Adapt test syntax to openfisca-core 25.2.2
* Improve Makefile

## 0.1.0 - [#](https://github.com/openfisca-ceq)

* Fisrt implementation of CEQ
