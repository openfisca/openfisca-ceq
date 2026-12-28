# Backlog openfisca-ceq

Discipline : toute tâche reportée vit ici, pas dans les conversations ni les sessions.

État (12/2026) : cœur 2.0.1 publié sur PyPI, scission terminée (PRs #95/#96 mergées),
site MkDocs en ligne (<https://openfisca.github.io/openfisca-ceq/>), wiki désactivé,
aucune PR ouverte. Les plans réalisés sont archivés dans `documentation/archive/`.

## Cœur (ce dépôt)

- [x] **Doc `gross_income`** : divergence handbook CEQ vs implémentation Banque mondiale Tunisie
      (scénario PDI dégénéré, pens=0) documentée dans `docs/concepts.md` et dans
      `gross_income.documentation` — issue #80 (fermée par la PR).
- [x] **Compléter les tests du cœur** : `openfisca_ceq/tests/test_statistics_and_education.py`
      (déciles : rang, pondération, par tête, < 10 ménages ; coûts unitaires d'éducation).
      Au passage, correction du `ValueError` des déciles quand il y a moins de ménages que
      de déciles (2.0.2).
- [x] **`decile_survey_income_per_capita`** calculait en fait sur `market_income_plus_pensions`
      (la variable `survey_income` est partie dans afrique-ouest à la scission). Gardé comme
      alias déprécié (`DeprecationWarning`) de `decile_market_income_plus_pensions_per_capita`
      en 2.1.0, car utilisé par 4 notebooks d'afrique-ouest ; retrait prévu en 3.0.
- [ ] **afrique-ouest : migrer les notebooks** (senegal, mali, cote_d_ivoire, example) de
      `decile_survey_income_per_capita` vers `decile_market_income_plus_pensions_per_capita`
      avant la 3.0 (et mettre à jour `ceq-tunisie/docs/reference/variables.md`).
- [x] **Déciles : dépendances non déclarées** : `household_weight` et
      `number_of_people_per_household` (fournies par les pays) documentées dans
      `docs/usage.md` et dans la `documentation` des déciles (2.1.0) ; pas de défaut dans
      le cœur (conflit avec les variables des pays).
- [x] **Import déprécié** `openfisca_survey_manager.statshelpers` → `…policy.statshelpers`
      (vérifier la version minimale de survey-manager qui l'expose).
- [x] **Homepage** : GitHub et pyproject pointent vers https://openfisca.github.io/openfisca-ceq/
- [x] **Checks CI requis** : la protection de `master` exige `Lint`, `Test (Python 3.11 à
      3.14)`, `Build` (strict). À mettre à jour si la matrice Python change.
- [x] **Ancien TODO (2020)** → repris dans openfisca/openfisca-ceq-afrique-ouest#3
      (points encore ouverts ; texte intégral : `git show 890d0f5:TODO`).
- [x] **Versions Python** : CI sur 3.11/3.12/3.13 ; plancher 3.11 aligné sur openfisca-core.
- [ ] **Alerte Dependabot #164 (critique)** : `tables` 3.10.2 (PyTables, RCE via attributs
      HDF5 dépicklisés, GHSA-3r7g-mq96-7hhc), tiré par `openfisca-survey-manager`. Pas de
      version corrigée à ce jour (plage vulnérable ≤ 3.11.1, dernière `tables` 3.11.1, revérifiée le 2026-12-11) ; suivre l'avis et relocker dès qu'un correctif sort (ou rendre `tables` optionnel
      côté survey-manager).
- [x] **Fin de Python 3.11** : décidé — on suit openfisca-core (`requires-python >=3.11`),
      donc 3.11 reste le plancher.
- [x] **Python 3.14** : ajouté à la matrice CI et aux classifiers (`tables` 3.11.1 publie des
      roues cp314 ; survey-manager 6.7.1 accepte `tables<4`). Tests YAML verts en local sur 3.14.
- [x] **Règles ruff élargies** : `select` = E4, E7, E9, F, UP, C4, B, I, SIM, RUF, LOG ;
      corrections auto + manuelles (B006/B008 → `None`, logger de module, `raise … from None`,
      `NamedTemporaryFile` en contexte) ; `ruff format --check` en CI (job Lint) et dans
      `make check-style`. Au passage : `year_stop_by_year_start` (branche `start`/`stop` de
      `variables_generator.py`) était un `zip` appelé avec `.items()` → `dict(pairwise(...))`.
- [x] **Branche taux variables dans le temps** (`variables_generator.py`, colonnes
      `start`/`stop`) : retirée (3 copies). Code mort : `build_label_by_code_coicop` ne garde
      que `tva`/`droits_douane`/`part_importation`, les classeurs CI/Mali/Sénégal n'ont pas de
      `start`/`stop`, ceq-tunisie n'importe que `CountryTaxBenefitSystem`. Variables générées
      identiques avant/après pour les 3 pays. À réécrire proprement si un pays en a besoin.

## Écosystème (autres dépôts — à coordonner)

- [ ] **ceq-tunisie : relock sur le cœur 2.x** (`openfisca-ceq>=1.0.4,<2` → `>=2,<3`).
      Analysé : seul `CountryTaxBenefitSystem` est consommé (compatible) ; le test
      `tests/unit/test_openfisca_ceq_import.py::test_import_data_ceq_correspondence_natif`
      casse (module parti dans afrique-ouest) → à retirer lors du relock. Dépôt avec du WIP
      non commité : ne rien committer sans coordination.
- [ ] **ceq-tunisie : finir MkDocs** (deps docs, job CI + Pages, sortir les notes d'analyse
      du nav public) — différé pour la même raison.
- [ ] **openfisca-ceq-afrique-ouest** : Pages non activées (API 404) ; branche locale
      `fix-survey-scenario` à solder ; notebooks non réadaptés (data-gated) ; trou du modèle
      harmonisé Sénégal (`autres_revenus_du_capital_brut` référencée mais absente du TBS) ;
      reprendre les tâches pays de l'ancien fichier `TODO` du cœur (supprimé ici, voir
      l'historique git : fiscalité des revenus non salariaux, accises, inversion des revenus
      nets Mali / Côte d'Ivoire).
- [x] **Transférer les issues pays** : soldé, le cœur n'a plus d'issue ouverte (#80 fermée).
- [ ] **survey-manager : import déprécié** — `policy/simulations.py` importe
      `openfisca_survey_manager.utils` (`DeprecationWarning` à l'import, 6.7.1 et `master`).
      Signalé en amont : openfisca/openfisca-survey-manager#405. Rien à faire ici ; suivre l'issue.

## Fait récemment

- [x] Nettoyage post-scission : suppression de `requirements.txt` (deps git des études),
      `TODO` (tâches pays), `.github/REMOVE_CIRCLECI_CHECKS.md` (obsolète), passation du
      26/11 ; Makefile élagué (cibles notebooks, `deps`/twine, installs redondantes de
      openfisca-core, `test-all`) + cibles `docs`/`docs-serve` ; config pytest/ruff purgée des
      fichiers disparus ; `dependabot.yml` passé à `uv` hebdomadaire groupé + github-actions.
- [x] Scission cœur / études (2.0.0, PR #95) ; site MkDocs hub (PR #96) ; afrique-ouest
      PRs #1 (MkDocs) et #2 (imports paresseux, retrait `coicop`) ; openfisca-senegal #108.
- [x] Deploy PyPI idempotent (`uv build`, `twine upload --skip-existing`, tag idempotent #99).
- [x] Cœur 2.0.1 : OpenFisca-Core `<47`, Survey-Manager ≥ 6.7 (#100).
- [x] Tests unitaires purs du cœur (YAML sans données) ; bug de signe `health_net_transfers` corrigé.
- [x] Wiki désactivé (cœur et afrique-ouest).
