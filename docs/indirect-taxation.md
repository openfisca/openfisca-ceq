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
    - une **combinaison linéaire** d'un chemin de paramètre et d'une part fixe
      (`0.597805*iscp.tabacs+0.201098`, décision Q257 a) : poste mixte pondéré par des parts
      de dépense (deux produits confondus dans la nomenclature, l'un à taux constant et
      l'autre à un taux du paquet pays qui varie dans le temps) ; valeur appliquée =
      `part_variable × paramètre + part_fixe`, les dates de changement restant celles du
      paramètre ;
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

**Poste mixte pondéré par une part de dépense** (décision Q257 a, 30/12/2026) : « Boissons
alcoolisées et tabac » au Mali mélange deux produits (alcool à 50 %, tabac à 32 % puis 37 %
depuis le 30/09/2022) sous un seul code de la nomenclature, qui ne porte que le taux du tabac.
Faute d'enquête malienne qui sépare les deux postes, la part de chacun est calculée sur
l'EHCVM Sénégal 2021 (`TaxeIneq_prdt_SEN_2021.dta`, `prod_id` 88 = boissons alcoolisées, 105 =
tabac ; builder `openfisca-ceq-afrique-ouest`), pondérée par les poids ménages (`pond_i`) :
part alcool 40,2195 %, part tabac 59,7805 %. Le taux appliqué combine la part fixe (alcool à
50 %) et la part variable sur le taux de tabac du paquet pays, d'où `0.597805*iscp.tabacs
+ 0.201098` dans `mali.csv` : 39,24 % avant le 30/09/2022, 42,23 % depuis. Source et calcul
détaillés en commentaire de la ligne.

Corriger la nomenclature elle-même reste possible ; la surcharge garde la trace du texte et
survit à une nouvelle version du fichier Dropbox.
