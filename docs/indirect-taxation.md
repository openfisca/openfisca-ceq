# Taxes indirectes — générateur de nomenclature

Le cœur fournit un générateur **générique** (mono-pays) de nomenclature de taxes
indirectes, dans
`openfisca_ceq.tools.indirect_taxation.consumption_items_nomenclature`.

!!! info "Configuration requise"
    Ce module lit sa configuration depuis la section `[ceq]` de `raw_data.ini`
    (openfisca-survey-manager) :

    - `consumption_items_directory` : dossier contenant les fichiers `Produits_<CODE>.xlsx` ;
    - `country_codes` : table pays → code ISO, p. ex.
      `senegal:SEN,mali:MLI,cote_d_ivoire:CIV`.

    La table pays n'est **plus codée en dur** : un code manquant lève une erreur explicite
    (`country_code(...)`).

## Fonctions principales

- `country_code(country)` — code ISO d'un pays, depuis la config.
- `build_label_by_code_coicop(country, …)` — table libellé ↔ code COICOP d'un pays,
  à partir de `Produits_<CODE>.xlsx`.
- `build_complete_label_coicop_data_frame(country, …)` — jointure avec la nomenclature
  COICOP complète.
- `build_tax_rate_by_code_coicop(country, tax_variables=…)` — taux de taxe par code COICOP.

!!! note "Comparaison multi-pays"
    Le générateur de **comparaison multi-pays** (assets `merged*`) a quitté le cœur en
    2.0 ; il vit désormais dans
    [openfisca-ceq-afrique-ouest](https://github.com/openfisca/openfisca-ceq-afrique-ouest).

## Accises

`add_coicop_item_to_tax_benefit_system` crée `droits_accises_poste_<code>` pour chaque produit
taxé et leur total `droits_accises` (accise comprise dans le prix hors TVA :
`depenses_ht × t / (1 + t)`). Le taux de chaque produit se lit dans cet ordre, la dernière
étape l'emportant :

1. **Nomenclature** : colonne d'accise de `Produits_<CODE>.xlsx` (`excise_by_country` :
   `taxes_specifiques` au Sénégal, `iscp` au Mali, `excise tax` en Côte d'Ivoire), dont chaque
   catégorie renvoie à un taux du paquet pays (`prelevements_obligatoires.impots_indirects`).
   Les catégories sans taux ad valorem sont signalées et non calculées.
2. **Surcharges par produit** (décision Q252 b) :
   `openfisca_ceq/tools/indirect_taxation/excise_overrides/<pays>.csv`, versionnées dans le
   cœur. Une ligne = un produit, repéré par son code (`nouveau_code_coicop`) **et** son libellé
   (`label`) dans la nomenclature, car les codes dédoublonnés `_item_n` dépendent de l'ordre
   des lignes. Colonne `accise` :
    - un chemin de paramètre du paquet pays (`droits_accises.textiles`, `iscp.bouillons`) : le
      paramètre porte taux, dates et références ;
    - un taux littéral (`0.15`), avec `date_effet` obligatoire (avant elle, 0) ;
    - `exonere` : le produit n'est pas taxé, même si la nomenclature le marque ;
    - `lacune` : taux ou champ non établi ; la nomenclature est conservée et la lacune
      signalée à chaque construction.

   Chaque ligne porte `texte`, `article` et `source` (refusée sinon) et, en `commentaire`, la
   raison de la surcharge. Une ligne qui ne trouve pas son produit est signalée à la
   construction, et le test `test_aucune_surcharge_orpheline` échoue (il lit la seule
   nomenclature et est sauté en CI, faute de fichier).
3. **Date** (prorata temporis, décision Q258 a) : le taux appliqué est le taux moyen de la
   période simulée, pondéré par jours. Les dates de changement sont celles du paramètre et la
   `date_effet` de la surcharge ; les jours sans valeur comptent pour 0. Un taux entré en
   vigueur en cours d'année compte au prorata : bouillons au Sénégal (15 % au 11/07/2021,
   soit 174 jours sur 365 en 2021), boissons en Côte d'Ivoire (02/01/2018, puis nouveau taux
   au 15/02/2018).

Corriger la nomenclature elle-même reste possible ; la surcharge garde la trace du texte et
survit à une nouvelle version du fichier Dropbox.
