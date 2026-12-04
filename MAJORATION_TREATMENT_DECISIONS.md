# MAJORATION_TREATMENT_DECISIONS.md

## Périmètre

Traitement des mentions de majoration des heures supplémentaires extraites par LLM pour l'année **2018** uniquement (`s3://mateomorin/legifrance/extraction/majoration/year=2018/shards/`).

Toutes les quantités de ce document portent sur 2018 et sont exprimées en **lignes concernées / lignes entrant dans l'étape**. Les dénominateurs changent donc d'une étape à l'autre.

---

## Étape 1 — Chargement et filtrage des extractions en erreur

**Données** : 2 128 lignes brutes dans les shards 2018.

**Décision** : écarter les extractions en erreur (champ d'erreur renseigné) — 11/2 128 lignes. Il reste 2 117 documents. Ces documents n'ont pas pu être traités par le LLM ; ils ne doivent pas être confondus avec les documents traités qui ne contiennent aucune mention.

**Décision** : séparer la table de métadonnées (référence, identifiants, dates, thèmes) de la table des mentions. Les métadonnées ne servent pas au nettoyage et sont conservées à part.

---

## Étape 2 — Éclatement des mentions et identification des documents sans mention

**Décision** : éclater la liste des mentions, une ligne par mention → 2 990 lignes.

**Décision** : conserver les documents dont la liste de mentions est vide, en leur attribuant la nature `aucune_mention` — 545/2 990 lignes. Le LLM a bien traité ces documents mais n'y a trouvé aucune mention de majoration : il n'y a ni citation, ni valeur, ni population à renseigner. Ils sont donc conservés comme une catégorie distincte des extractions en erreur de l'étape 1, et distincte des natures indéterminées de l'étape 8. Ces 545 lignes ne traversent pas les étapes de nettoyage suivantes ; les 2 445 lignes restantes les traversent.

---

## Étape 3 — Suppression des mentions non détaillées en doublon

**Problème** : pour une même référence, une même nature et une même population, l'extraction produit parfois une mention sans palier et une autre avec paliers.

**Décision** : supprimer la version sans palier quand la même référence possède déjà une version détaillée — 34/2 445 lignes. La version avec paliers contient l'information ; la version vide n'apporte rien.

---

## Étape 4 — Suppression des règles sur les jours non travaillés sans heures supplémentaires

**Problème** : les accords contiennent des majorations pour travail le week-end, les jours fériés, le samedi ou le dimanche, qui ne sont pas des heures supplémentaires.

**Décision** : supprimer une mention qui évoque un jour non travaillé **et** ne mentionne à aucun endroit les heures supplémentaires — 37/2 411 lignes. Une mention qui évoque à la fois un jour non travaillé et les heures supplémentaires est conservée : la majoration porte bien sur des heures supplémentaires.

---

## Étape 5 — Éclatement des paliers

**Décision** : éclater la liste des paliers, une ligne par palier → 2 934 lignes. Chaque ligne décrit désormais une tranche de majoration unique.

---

## Étape 6 — Suppression des règles conventionnelles sans aucune valeur

**Problème** : certaines règles conventionnelles n'ont ni rang de début ou de fin, ni volume d'heures de début ou de fin, ni taux. Elles annoncent une règle sans en donner les paramètres.

**Décision** : supprimer une règle conventionnelle dont les cinq champs de valeur sont tous vides — 235/2 934 lignes. Les rappels ne sont pas concernés par ce filtre (un rappel peut être décrit sans paramètres chiffrés).

---

## Étape 7 — Rappels redondants avec une règle conventionnelle par défaut

**Problème** : une même référence et une même population peuvent contenir à la fois un rappel de la majoration légale et une règle conventionnelle qui ne fait que recopier les paramètres légaux. Le rappel est alors une répétition.

Deux jeux de paramètres sont considérés comme la majoration légale par défaut :
- volume de 1 à 8 heures supplémentaires, taux de 25 % ;
- volume débutant à 9 heures supplémentaires sans volume de fin, taux de 50 %.

**Décision** : quand une référence et une population contiennent ces deux jeux de paramètres par défaut, supprimer le rappel — 25/2 699 lignes.

**Décision** : quand une règle conventionnelle porte exactement l'un de ces deux jeux de paramètres par défaut et que la même référence et la même population contiennent un rappel, la reclasser en rappel — 41/2 699 lignes. Elle ne fixe rien de nouveau.

Après cette étape : 2 674 lignes.

---

## Étape 8 — Traitement des natures indéterminées

**Problème** : 110/2 674 mentions ont une nature indéterminée, c'est-à-dire que l'extraction n'a pas su dire s'il s'agissait d'un rappel ou d'une fixation nouvelle. Cette nature est distincte de `aucune_mention` : ici le LLM a trouvé une mention mais n'a pas su la classer.

**Décision** : supprimer les indéterminées qui n'ont aucune valeur (ni rang, ni volume, ni taux) — 109/110. Elles ne sont pas exploitables.

**Décision** : vérifier les indéterminées restantes (1/110) sur deux critères : présence de valeurs chiffrées, et mention explicite des heures supplémentaires dans la citation. Aucune ne porte uniquement sur des horaires particuliers sans heures supplémentaires (0/110). La seule indéterminée restante est donc reclassée en règle conventionnelle — 1/110.

Après cette étape, il ne reste plus aucune nature indéterminée.

---

## Étape 9 — Suppression des règles sans valeur portant sur des jours non travaillés

**Périmètre** : règles conventionnelles qui n'ont ni rang ni volume — 162 lignes sur les 1 661 règles conventionnelles de cette étape — et qui ne s'appliquent pas globalement.

**Décision** : dans ce sous-ensemble, supprimer les règles qui parlent de repos ou de jours non travaillés sans mentionner les heures supplémentaires — 12/162 lignes (jours de repos travaillés).

**Décision** : dans ce même sous-ensemble, supprimer les règles qui parlent de rachat de jours de repos, de RTT ou de congés — 4/162 lignes. Ce sont des dispositifs de rachat de jours, pas des majorations d'heures supplémentaires.

---

## Étape 10 — Suppression des mentions d'horaires particuliers sans heures supplémentaires

**Problème** : certaines majorations portent sur le travail de nuit, le travail après une certaine heure, le soir, le week-end ou les jours fériés, sans être des heures supplémentaires.

**Décision** : supprimer toute mention qui évoque un horaire particulier **et** ne mentionne jamais les heures supplémentaires — 3/2 549 lignes. Une mention qui évoque un horaire particulier **et** les heures supplémentaires est conservée.

Exemples supprimés : majoration des heures de nuit à 25 % comprenant déjà l'indemnité de nuit ; majoration des heures effectuées la nuit à 50 % ; rémunération de 12 heures de présence pour un mouvement de nuit.

Après cette étape : 2 546 lignes, dont 885 rappels et 1 661 règles conventionnelles.

---

## Étape 11 — Calcul de la période du seuil de déclenchement

**Principe** : la période du seuil est déduite **uniquement de la valeur numérique du seuil de déclenchement**, exprimée en heures travaillées sur la période. Le texte de la citation n'est pas utilisé pour ce calcul : il produit trop de faux positifs (mentions de « 1 575 heures annuelles » lues comme hebdomadaires, par exemple). Le texte n'est utilisé que dans deux cas explicitement signalés ci-dessous, où il tranche entre deux périodes.

**Décision** : classer le seuil selon les bornes suivantes, appliquées à l'identique à toutes les années :

- moins de 35 heures : seuil anormal, à traiter à part ;
- de 35 à 48 heures : hebdomadaire ;
- de 48 à 200 heures : mensuel ;
- de 200 à 800 heures : trimestriel ;
- de 800 à 2 200 heures : annuel ;
- plus de 2 200 heures : seuil anormal, à traiter à part.

### Seuils sous 35 heures

**Problème** : 9/1 661 règles conventionnelles ont un seuil inférieur à 35 heures. Quatre situations existent : temps de travail légal inférieur à 35 heures, heures complémentaires (temps partiel), horaires journaliers, ou compteur d'heures cumulées.

**Décision** : supprimer les seuils sous 35 heures dont la citation mentionne des heures complémentaires — 1/1 661 lignes (temps partiel, hors champ des heures supplémentaires).

**Décision** : supprimer les seuils sous 35 heures inférieurs ou égaux à 23, dont la période de décompte n'est pas renseignée et dont la citation ne mentionne pas d'heures complémentaires — 3/1 661 lignes. Ce sont des horaires journaliers exceptionnels, pas des heures supplémentaires.

**Décision** : pour les 5 seuils sous 35 heures restants, ne pas inventer de borne : mettre « hebdomadaire » par défaut quand la période de décompte n'est pas renseignée — 4/5 lignes ; recopier la période de décompte quand elle est renseignée — 1/5 ligne.

### Seuils classés trimestriels

**Problème** : 24 seuils tombent entre 200 et 800 heures. Ce classement mélange quatre cas : forfaits annuels en jours, contingents annuels d'heures supplémentaires, vrais trimestres, et périodes dont la longueur n'est pas dite.

**Décision** : supprimer les forfaits annuels en jours — 11/1 657 lignes. Ces seuils (entre 200 et 235) sont exprimés en jours travaillés par an et non en heures supplémentaires ; la citation parle de jours et aucune condition particulière ne mentionne de contingent.

**Décision** : reclasser en contingent annuel les seuils trimestriels dont la condition particulière mentionne un contingent ou dont la période de décompte est annuelle — 5/1 657 lignes.

**Décision** : conserver en trimestriel les seuils supérieurs à 400 heures — 6/1 657 lignes. Le seuil trimestriel légal est de 455 heures ; 455 et 455,01 sont donc bien trimestriels.

**Décision** : signaler pour reclassement manuel les seuils trimestriels restants — 2/1 657 lignes, toutes à 303 heures. La citation ne dit rien de la période (paliers de la 1re à la 35e heure puis au-delà) : 303 heures pourrait correspondre à deux mois, mais rien dans le texte ne le confirme, et cela pourrait être une autre période comme un contingent partiel ou une erreur de saisie. Aucune période n'est donc attribuée automatiquement : ces lignes portent la valeur `a_reclasser_manuellement`.

### Seuils de 900 à 1 000 heures

**Problème** : six seuils se situent entre 900 et 1 000 heures et ne peuvent pas être annuels (une année de travail vaut environ 1 607 heures). Ce sont des seuils exprimés sur une période de référence de **26 semaines**, c'est-à-dire un semestre :

- 910 heures = 35 heures par semaine × 26 semaines ;
- 949 heures = 36,5 heures par semaine × 26 semaines.

**Décision** : reclasser en semestriel les seuils de 900 à 1 000 heures dont la citation nomme explicitement une période de référence de 26 semaines — 4/1 657 lignes : deux lignes à 910 heures et deux lignes à 949 heures, toutes issues de la référence A06818004010, dont la citation indique « période de référence (26 semaines) ».

**Décision** : signaler pour reclassement manuel les seuils de 900 à 1 000 heures dont la citation ne donne pas la longueur de la période de référence — 2/1 657 lignes, à 910 heures (référence T01718000371 : « au-delà de 910 heures sur la période de référence », sans durée indiquée). L'arithmétique suggère également 26 semaines, mais le texte ne le dit pas : la même valeur 910 peut être conservée sans être attribuée à une période.

### Seuils annuels

**Décision** : conserver tous les autres seuils annuels — 304 lignes. Les valeurs inférieures à 1 600 heures correspondent à des populations à temps de travail réduit ou avec davantage de jours de repos ; les valeurs supérieures à 1 608 heures correspondent à des forfaits annuels en heures et les heures mentionnées sont des heures supplémentaires venant s'ajouter au forfait. Dans les deux cas, la période reste annuelle.

### Résultat

| Période du seuil | Règles conventionnelles |
|---|---|
| hebdomadaire | 787 |
| annuel | 304 |
| mensuel | 53 |
| trimestriel | 6 |
| contingent annuel | 5 |
| semestriel (26 semaines) | 4 |
| à reclasser manuellement | 4 |
| seuil non renseigné | 483 |
| **Total** | **1 646** |

Les 4 lignes à reclasser manuellement regroupent les 2 seuils à 303 heures et les 2 seuils à 910 heures sans période indiquée.
