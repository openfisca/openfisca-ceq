# Backlog openfisca-ceq

Discipline : toute tâche reportée vit ici, pas dans les conversations ni les sessions.

État (12/2026) : cœur 2.0.1 publié sur PyPI, scission terminée (PRs #95/#96 mergées),
site MkDocs en ligne (<https://openfisca.github.io/openfisca-ceq/>), wiki désactivé,
aucune PR ouverte. Les plans réalisés sont archivés dans `documentation/archive/`.

## Cœur (ce dépôt)

- [ ] **Doc `gross_income`** : divergence handbook CEQ vs implémentation Banque mondiale Tunisie
      (scénario PDI dégénéré, pens=0) — issue #80.
- [ ] **Compléter les tests du cœur** : déciles `decile_*_per_capita` (statistiques
      multi-ménages) et valorisation des coûts unitaires d'éducation
      (`add_ceq_education_unit_cost`) non couverts.
- [x] **Homepage** : GitHub et pyproject pointent vers https://openfisca.github.io/openfisca-ceq/
- [x] **Checks CI requis** : la protection de `master` exige `Lint`, `Test (Python 3.11)`,
      `Test (Python 3.12)`, `Build` (strict). À mettre à jour si la matrice Python change.
- [x] **Ancien TODO (2020)** → repris dans openfisca/openfisca-ceq-afrique-ouest#3
      (points encore ouverts ; texte intégral : `git show 890d0f5:TODO`).
- [x] **Versions Python** : CI sur 3.11/3.12/3.13 ; fin de 3.11 à décider plus tard.
- [ ] **Alerte Dependabot #164 (critique)** : `tables` 3.10.2 (PyTables, RCE via attributs
      HDF5 dépicklisés), tiré par `openfisca-survey-manager`. Pas de version corrigée à ce
      jour ; suivre l'avis et relocker dès qu'un correctif sort (ou rendre `tables` optionnel
      côté survey-manager).
- [ ] **Fin de Python 3.11** : à décider (CI 3.11/3.12/3.13 ; checks requis à ajuster).
- [ ] **pre-commit** : `ruff-pre-commit` figé en v0.8.4 ; aligner sur la version verrouillée.
- [ ] **Règles ruff élargies** : ruff 0.17 active par défaut UP, C4, B, I, SIM, RUF, LOG
      (123 constats sur `openfisca_ceq`, dont 65 corrigibles auto). On a figé
      `select = ["E4", "E7", "E9", "F"]` ; adopter les nouvelles règles délibérément
      (PR dédiée `ruff check --fix` + revue de B006/B008), et `ruff format` (3 fichiers).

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
- [ ] **Transférer les issues pays** restantes vers le dépôt études (le cœur n'a plus que #80).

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
