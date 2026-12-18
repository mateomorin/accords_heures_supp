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

---

## Étape 12 — Traitement de la période de décompte (haute confiance)

**Principe** : `periode_decompte` est la période de référence du `rang` (numéro de l'heure dans la période, heures légales comprises) et du `volume` (nombre d'heures supplémentaires, base légale exclue). Les deux peuvent coexister légitimement : `rang = volume + durée légale` (36→43 en rang correspond à 1→8 en volume). Un rang de 36 correspond à la 36e heure d'une semaine, un rang de 1 608 à la 1 608e heure d'une année.

**Suppression des paliers à bas rang (14-24)** : 6/2 531 lignes portent une borne de rang entre 14 et 24 heures (bornes exclues). Quatre lignes ont un rang recopié depuis le volume mensuel (« 20 premières heures supplémentaires ») : la borne 20 est un volume, pas un rang, et elles sont traitées par la règle de recopie. Les deux autres ne sont pas des rangs d'heures supplémentaires et sont supprimées, car leur citation trahit la vraie nature de la valeur :

- un horaire dans la journée (notation « de Xh à Yh » ou « après Xh ») ;
- une durée hebdomadaire inférieure à 35 heures, c'est-à-dire une base de temps partiel ou un contingent horaire mensuel non contractuel.

En 2018, les deux paliers supprimés sont (vérifiés sur les documents sources) :

- un palier à rang 21 (« toute heure de FFP réalisée au-delà de la 20ème heure par semaine », 25 %) : la majoration porte sur les heures de face-à-face pédagogique d'un formateur à 40 h/semaine, c'est une allocation de temps de formation, pas des heures supplémentaires ;
- un palier à rang 23,17→35 (« 24 heures hebdomadaire − 4 pauses », « payées à 100 % ») : base contractuelle de 24 h/semaine pour l'équipe de fin de semaine ; la bande 23,17→35 est une bande d'heures complémentaires payée au taux de base, sans majoration. La part réellement majorée (au-delà de 35 h, taux légal) est conservée en tant que palier suivant, rang 35,01.

Il reste 2 529 lignes.

**Décision** : ne traiter la recopie que lorsque les deux bornes sont égales — `rang_debut == volume_debut` et `rang_fin == volume_fin`, deux bornes absentes comptant comme égales — 285/2 529 lignes. Une égalité sur la seule borne de début n'est pas traitée.

**Décision** : arbitrer la copie avec les règles suivantes, appliquées dans cet ordre :

1. **Rang ≤ 14** : un rang de 1 à 14 heures ne peut pas être un rang de travail hebdomadaire ; c'est un volume. Le rang est vidé — 256/285 lignes.
2. **Chaîne de paliers** : une chaîne commençant à 1 (`1→a`, puis `a+1→…`) dans la même citation est une chaîne de volumes. Le rang est vidé — 12/285 lignes.
3. **Texte de volume** : mention de `contingent`, de `X premières heures supplémentaires`, de `Xe heure supplémentaire` ou de `heures supplémentaires au-delà de N heures`. Le rang est vidé — 3/285 lignes. Les tournures de rang (`au-delà de la Nème heure`, `sur une période de N semaines`) ne déclenchent pas cette règle.
4. **Texte de rang** : seules les tournures `de X à Y heures` et `entre X et Y heures`, avec `X >= 15`, comptent. Le volume est vidé — 8/285 lignes.
5. **Base habituelle** : un rang de 35 ou 36 heures est hebdomadaire ; un rang de 151,67 heures (tolérance ±1.01) est mensuel ; un rang ≥ 1 400 heures est annuel. Un palier chaîné de proche en proche après 35/36 (ou 151,67) — `35→a`, `a+1→…` — est aussi un rang. Toute autre valeur ne déclenche pas la règle. Le volume est vidé — 3/285 lignes.

**Décision** : si aucune règle ne tranche, conserver les deux colonnes et laisser la ligne ambiguë (`copie_indeterminee`) — 3/285 lignes (141, 221 et 201 heures). Ces lignes sont reprises manuellement.

**Décision** : calculer la base explicite `rang_debut - volume_heures_debut` (ou `rang_fin - volume_heures_fin`) quand le rang et le volume sont renseignés et différents. Cette base retrouve les heures contractuelles de la période : 35, 151,67, 910 ou 1 607 heures. C'est le signal le plus fort, prioritaire sur le rang seul — 237/2 529 lignes.

**Décision** : une fois une valeur retenue comme rang ou comme base explicite, lui attribuer sa période selon les bandes de haute confiance suivantes. Cette étape ne décide pas si la valeur est un rang ou un volume : c'est le rôle des règles ci-dessus, et notamment de R5.

- 14h ou moins : un rang de 1 à 14 heures n'est pas un rang de travail hebdomadaire : c'est un volume ou une heure journalière. Les valeurs rencontrées sont déjà couvertes par la recopie (R1) et la règle du volume borné à 14 heures ; aucune règle dédiée n'est nécessaire, les valeurs restantes sont déclarées ambiguës (`rang_sous_15`) ;
- 14 à 24 heures : non attribuable avec confiance. Les paliers dont la citation indique un horaire dans la journée ou une durée hebdomadaire inférieure à 35 heures sont supprimés en amont (cf. suppression ci-dessus) ; les valeurs restantes sont déclarées ambiguës (`basse_valeur`) ;
- 24 à 48 heures : hebdomadaire (couvre le temps plein et les horaires spécifiques qui restent des équivalent temps plein, par exemple pour les équipes du weekend) ;
- 120 à 208 heures : mensuel (ancre 151,67 ; la bande couvre aussi le temps partiel mensuel) ;
- 800 à 1 248 heures : semestriel (ancre 910, soit 35 heures sur 26 semaines) ;
- 1 400 heures et plus : annuel (ancre 1 607 ; les valeurs supérieures à 2 200 restent annuelles).

**Décision** : ne pas attribuer de période trimestrielle. La bande 400 à 624 heures est laissée ambiguë, car elle peut aussi correspondre à une période annuelle. Les valeurs déjà étiquetées `trimestriel` par le LLM et non confirmées par un signal de haute confiance sont également déclarées ambiguës — 38/2 529 lignes.

**Décision** : laisser ambiguës les valeurs hors bandes : 49 à 119, 209 à 399, 625 à 799 et 1 249 à 1 399 heures. Un rang de 1 à 14 heures n'est pas un rang de travail hebdomadaire : c'est un volume ou une heure journalière. Ces lignes ne reçoivent pas de période à cette étape.

**Décision** : appliquer les preuves dans cet ordre : base de début, base de fin, rang de début, puis rang de fin. Le rang de fin n'est utilisé que si le rang de début est absent, pour ne pas masquer un rang de début suspect. Si les deux bases donnent des périodes différentes, la ligne est déclarée ambiguë (`conflit_base`) au lieu d'être tranchée.

**Décision** : à défaut de toute autre preuve et d'une période LLM, classer hebdomadaire un volume borné d'au plus 14 heures — `1→8`, `1→4`, `5→8`, borne inférieure absente comprise (`→8`) — 100/2 529 lignes. La règle s'applique aussi aux lignes dont le rang recopié a été vidé. Au-delà de 14 heures, ou quand la borne haute manque, le volume seul reste ambigu.

**Décision** : remplacer `periode_decompte` par la valeur de haute confiance quand elle existe. Une valeur existante différente est corrigée ; une valeur manquante est imputée ; une valeur existante sans signal de haute confiance est conservée. Les lignes ambiguës restent sans période.

### Résultat

| Statut | Lignes |
|---|---|
| conservé | 939 |
| corrigé | 60 |
| imputé | 355 |
| ambigu | 1 175 |
| **Total des mentions** | **2 529** |

Les 545 documents `aucune_mention` sont comptés à part et n'ont pas de période de décompte.

### Corrections appliquées

| Valeur LLM | Valeur retenue | Lignes |
|---|---|---|
| annuel | hebdomadaire | 25 |
| mensuel | hebdomadaire | 21 |
| trimestriel | hebdomadaire | 6 |
| trimestriel | semestriel | 4 |
| annuel | mensuel | 4 |
| **Total** | | **60** |

Les corrections viennent de la base explicite pour 12 lignes et du rang pour 48 lignes.

### Imputations appliquées

| Valeur imputée | Lignes |
|---|---|
| hebdomadaire | 349 |
| annuel | 5 |
| mensuel | 1 |
| **Total** | **355** |

Les imputations viennent du rang pour 195 lignes, de la base explicite pour 60 lignes et du volume borné à 14 heures pour 100 lignes.

### Valeurs finales

| Période de décompte | Mentions |
|---|---|
| hebdomadaire | 932 |
| annuel | 353 |
| mensuel | 65 |
| semestriel | 4 |
| non renseignée (ambiguë) | 1 175 |
| **Total** | **2 529** |

### File de relecture manuelle

Les 1 175 lignes ambiguës portent `periode_decompte_statut = "ambigu"` et une raison dans `periode_decompte_source` :

| Raison | Lignes |
|---|---|
| aucune valeur de rang ou de volume | 977 |
| rang copié depuis le volume | 80 |
| volume seul, pas encore traité | 62 |
| trimestriel non confirmé | 38 |
| rang inférieur à 15 heures | 12 |
| copie indéterminée | 3 |
| rang hors bande | 3 |
| **Total** | **1 175** |

La raison `basse_valeur` (rang de début entre 14 et 24 heures sans signal de haute confiance) n'affecte aucune ligne en 2018 : les paliers concernés y sont soit des recopies, soit supprimés en amont. Elle peut apparaître sur les autres années.

Pour reprendre la table, il suffit de filtrer sur `periode_decompte_statut == "ambigu"` et de renseigner `periode_decompte` manuellement. Les lignes `aucune_mention` sont hors de cette file : elles n'ont aucune mention à traiter.

## Étape 13 — Résolution des ambiguïtés résiduelles (règles de haute confiance, approuvées le 2026-12-10)

**Contexte** : après l'étape 12, 1 175 lignes de 2018 restent ambiguës. Un audit des fichiers 2018–2025 a mis en évidence quatre signaux robustes, sans faux positif constaté. Les règles ci-dessous sont appliquées dans `add_periode_decompte`, après les règles d'étape 12.

**R1 — Échelle légale hebdomadaire** : **Décision** : un palier sans période LLM et sans volume, dont le rang est le premier palier de l'échelle légale hebdomadaire — `1→8` ou `9→` (borne haute absente) — est l'échelle statutaire 125 %/150 % lue comme rang. Le rang est transféré dans le volume et la ligne est imputée `hebdomadaire` (source `volume_hebdo`, via la règle du volume borné à 14 heures). Les autres rangs sous 15 heures (par exemple `9→17`) restent ambiguës (`rang_sous_15`). En 2018 : 9 lignes (76 sur 2018–2025).

**R2a — Bande hebdomadaire étendue à 49 heures** : **Décision** : la bande hebdomadaire devient 24→49 heures. Un rang de 49 est le compteur « au-delà de 48 heures » de la semaine de 48 h (48 + 1), pas une valeur hors bande. En 2018 : 1 ligne imputée (T05018000332) et 3 lignes déjà résolues par le LLM (`hebdomadaire`) voient leur source réattribuée de `llm` à `rang`.

**R2b — Chaîne de paliers au-dessus de 208 heures** : **Décision** : un mois ne peut pas contenir plus de 208 heures (48 h/semaine × 52/12). Dans la même mention (référence + citation), si la plus grande borne de la chaîne de paliers est dans l'intervalle (208, 800] et que la citation ne mentionne pas de cycle de « N semaines », chaque palier de la chaîne dont une borne dépasse 119 heures est imputé ou corrigé `annuel`. La règle s'applique aussi aux lignes dont la bande mensuelle (120→208 h) avait imputé `mensuel` : l'argument physique prime sur la bande. En 2018 : 15 lignes devenues annuelles (chaîne 175→320 h de T04418000157, chaîne de T07519007530, chaînes de T04319000335 et palier 341 h de T08518000003, palier 131→250 h de T05718000225, et les volumes seuls de T02118000336, T02518000470 et T07519008891).

**R2c — Cycle de N semaines n'est pas mensuel** : **Décision** : la bande mensuelle n'est pas appliquée quand la citation mentionne explicitement un cycle multi-semaines (« N semaines », dont deux, quatre, cinq, huit, treize) : une base de 4 ou 5 semaines (140 ou 175 heures) tombe dans la bande mensuelle sans être un mois. La ligne retombe sur la valeur LLM s'il y en a une (conservée), sinon elle reste ambiguë. En 2018 : aucune ligne ; sur 2018–2025 la règle protège environ 50 lignes qui auraient été corrigées ou imputées `mensuel` à tort (par exemple T06224061155 de 2024, « 4 semaines x 8 heures »).

**R3 — Contingent annuel** : **Décision** : une copie non résolue dont le rang est exactement l'heure au-dessus du seuil de déclenchement (`rang_debut = seuil + 1`), avec un seuil supérieur à 49 heures, et dont le document mentionne « contingent » (citation de n'importe quel palier) ou dont la période du seuil est `contingent_annuel`, est un compteur de contingent annuel. Le rang est vidé, le volume est conservé, et `annuel` est imputé avec la source `contingent_annuel`. La garde `seuil > 49` exclut le compteur hebdomadaire « 49 = 48 + 1 ». En 2018 (et sur les huit années) : 2 lignes, T08518000003 (201/200, « contingent » dans le document) et T02618000068 (221/220, seuil `contingent_annuel`). La ligne similaire T02119000706 (141/140, « période de 4 semaine », sans contingent) reste correctement en relecture.

### Résultat (2018)

| Statut | Lignes |
|---|---|
| conservé | 941 |
| corrigé | 59 |
| imputé | 379 |
| ambigu | 1 150 |
| **Total des mentions** | **2 529** |

### Corrections appliquées

| Valeur LLM | Valeur retenue | Lignes |
|---|---|---|
| annuel | hebdomadaire | 25 |
| mensuel | hebdomadaire | 21 |
| trimestriel | hebdomadaire | 6 |
| trimestriel | semestriel | 4 |
| annuel | mensuel | 3 |
| **Total** | | **59** |

Les corrections viennent de la base explicite pour 12 lignes et du rang pour 47 lignes.

### Imputations appliquées

| Valeur imputée | Lignes |
|---|---|
| hebdomadaire | 359 |
| annuel | 20 |
| **Total** | **379** |

Les imputations viennent du rang pour 209 lignes, du volume borné à 14 heures pour 109 lignes, de la base explicite pour 60 lignes et du contingent annuel pour 1 ligne.

### Valeurs finales

| Période de décompte | Mentions |
|---|---|
| hebdomadaire | 942 |
| annuel | 370 |
| mensuel | 63 |
| semestriel | 4 |
| non renseignée (ambiguë) | 1 150 |
| **Total** | **2 529** |

### File de relecture manuelle

| Raison | Lignes |
|---|---|
| aucune valeur de rang ou de volume | 977 |
| rang copié depuis le volume | 72 |
| volume seul, pas encore traité | 59 |
| trimestriel non confirmé | 38 |
| rang inférieur à 15 heures | 3 |
| copie indéterminée | 1 |
| **Total** | **1 150** |

La raison `rang_hors_bande` n'affecte plus aucune ligne en 2018 depuis l'étape 13 : la bande hebdomadaire couvre 49 heures et les valeurs de 209 à 399 heures des chaînes à plus de 208 heures sont annuelles (R2b).

## Étape 14 — Résolution des volumes seuls (règles de haute confiance, approuvées le 2026-12-10)

**Contexte** : après l'étape 13, 59 lignes de 2018 restent ambiguës avec la raison `volume_non_traite` : elles ne portent qu'un volume (ni rang, ni période LLM) et aucun signal d'étape 12/13 ne tranche. Sur les huit années 2018–2025, un audit ligne à ligne a mis en évidence des signaux supplémentaires sans faux positif constaté. Les règles ci-dessous s'appliquent dans `add_periode_decompte`, après les règles d'étapes 12 et 13, aux lignes sans rang (y compris celles dont le rang a été vidé comme recopie à l'étape 12 : la lecture volume y est déjà confirmée et la question de la période est la même). Elles ne s'appliquent jamais aux lignes qui portent encore un rang.

**Principe physique** : le volume ne compte que les heures supplémentaires, contrairement au rang qui inclut les heures légales. Le volume maximal est donc d'environ 25 heures par semaine (semaine de 60 heures) et d'environ 108 heures par mois (25 h × 52/12). Les bandes d'heures travaillées de l'étape 12 (120–208, 800–1248, ≥ 1400) ne s'appliquent pas aux volumes seuls. D'où : un volume de 49 heures ou moins est compatible avec l'hebdomadaire ; au-delà de 108 heures, l'hebdomadaire est exclu ; au-delà de 208 heures, le mensuel est exclu (un mois ne contient pas plus de 208 heures travaillées) ; entre 108 et 208 heures, la valeur `mensuel` du LLM est protégée car elle correspond au plus souvent à un horaire contractuel mensualisé (151,67 = 35 h × 52/12, 169 = 39 h, 186 = 43 h), pas à un compteur d'heures supplémentaires.

**Tournure de comptage annuel** : les expressions suivantes dans la citation indiquent un compteur annuel : « durée annuelle », « contingent annuel », « plafond annuel », « cap annuel », « heures par an », « heures annuelles », « sur/dans l'année » (sauf suivi d'une année à quatre chiffres), « l'année civile », « l'exercice ». Les deux formes d'apostrophe (U+2019 et ASCII) sont gérées.

**V1 — Seuil annuel de la ligne** : **Décision** : un volume seul sans période LLM dont la période du seuil est `annuel` ou `contingent_annuel` est un compteur annuel : le seuil de la ligne dédoublonne les documents qui fixent à la fois un seuil hebdomadaire et un contingent annuel. `annuel` est imputé (source `periode_seuil`). En 2018 : 24 lignes (89 sur 2018–2025).

**V2 — Seuil hebdomadaire de la ligne** : **Décision** : un volume seul sans période LLM dont la période du seuil est `hebdomadaire` et dont la plus grande borne ne dépasse pas 49 heures est un compteur hebdomadaire. `hebdomadaire` est imputé (source `periode_seuil`). La borne de 49 heures exclut les 18 lignes (sur huit années) où le compteur est annuel mais dont le seuil a été extrait hebdomadairement : elles restent en relecture. En 2018 : 29 lignes, toutes des paliers ouverts `1→` ou `9→` de l'échelle hebdomadaire (876 sur 2018–2025).

**V3 — Palier ouvert 9→ de l'échelle légale** : **Décision** : un palier ouvert `9→` sans seuil ni tournure de comptage annuel est le second palier de l'échelle statutaire 125 %/150 % (l'échelle des huit premières heures), lue comme volume. `hebdomadaire` est imputé (source `volume_hebdo`). En 2018 : 46 lignes (493 sur 2018–2025), toutes vérifiées sur les citations (« 25 % pour les huit premières heures et 50 % au-delà »).

**V4 — Tournure de comptage annuel en citation** : **Décision** : un volume seul sans période LLM dont la citation contient une tournure de comptage annuel (cf. principe ci-dessus) est un compteur annuel. `annuel` est imputé (source `citation_annuelle`). En 2018 : 10 lignes (97 sur 2018–2025).

**R4c — Valeur LLM contredite par une tournure annuelle** : **Décision** : une ligne sans rang dont la valeur LLM est `hebdomadaire` ou `mensuel`, dont la plus grande borne du volume dépasse 49 heures et dont la citation contient une tournure de comptage annuel, est corrigée `annuel` (source `citation_annuelle`). La borne de 49 heures protège les compteurs hebdomadaires légitimes (par exemple « les 8 premières heures du contingent annuel »). En 2018 : 1 ligne, A07518031808 (1→220 heures, « dans la limite du contingent annuel », LLM `hebdomadaire`) (6 lignes sur 2018–2025).

**R4a — Volume au-delà de 208 heures** : **Décision** : une ligne sans rang dont la valeur LLM est `hebdomadaire` ou `mensuel` et dont la plus grande borne du volume est dans l'intervalle (208, 800], sans cycle de « N semaines » dans la citation, est corrigée `annuel` (source `volume_annuel`). En 2018 : aucune ligne (7 sur 2018–2025, par exemple T07722007953 de 2022 : paliers 1→220, 221→239, 240→259, 260→). Les valeurs `trimestriel` et `semestriel` ne sont jamais corrigées par le volume : la zone (208, 800] a été vérifiée sur les huit années et ne contient aucune ligne de ces valeurs ; elles restent ambiguës (`trimestriel_non_confirme`) ou conservées, comme avant.

**R4b — Valeur hebdomadaire au-delà de 108 heures** : **Décision** : une ligne sans rang dont la valeur LLM est `hebdomadaire` et dont la plus grande borne du volume est dans l'intervalle (108, 208], sans cycle de « N semaines », est corrigée `annuel` (source `volume_annuel`) : le volume maximal hebdomadaire est d'environ 25 heures. Les valeurs `mensuel` de cet intervalle ne sont pas corrigées (lissage mensuel de l'horaire contractuel, cf. principe physique). En 2018 : aucune ligne (3 sur 2018–2025).

**R4d — Valeur hebdomadaire entre 49 et 108 heures** : **Décision** : une ligne sans rang dont la valeur LLM est `hebdomadaire` et dont la plus grande borne du volume est dans l'intervalle (49, 108], sans cycle de « N semaines » ni tournure de comptage annuel, n'est ni corrigée ni conservée : une semaine ne peut pas comporter plus d'environ 25 heures supplémentaires, mais le mensuel n'est pas démontré (temps partiel possible). La ligne est renvoyée en relecture avec la raison `volume_hors_bande`. En 2018 : 2 lignes, T04418000012 (1→70 et 71→) (4 lignes sur 2018–2025, avec T06919004799 de 2019 : 1→80 et 81→).

**Décision** : la période du seuil ne sert jamais à corriger une valeur LLM, seulement à imputer (V1, V2). Un audit sur les huit années a montré que « seuil hebdomadaire + valeur LLM longue » regorge de faux positifs : les paiements forfaitaires « par mois » (mensuel juste) et les annualisations « fin de période », « année civile » (annuel juste) cohabitent légitimement avec un seuil hebdomadaire. Aucune règle sûre n'en est tirée.

### Résultat (2018)

| Statut | Lignes |
|---|---|
| conservé | 938 |
| corrigé | 60 |
| imputé | 488 |
| ambigu | 1 043 |
| **Total des mentions** | **2 529** |

### Corrections appliquées

| Valeur LLM | Valeur retenue | Lignes |
|---|---|---|
| annuel | hebdomadaire | 25 |
| mensuel | hebdomadaire | 21 |
| trimestriel | hebdomadaire | 6 |
| trimestriel | semestriel | 4 |
| annuel | mensuel | 3 |
| hebdomadaire | annuel | 1 |
| **Total** | | **60** |

Les corrections viennent de la base explicite pour 12 lignes, du rang pour 47 lignes et de la tournure annuelle en citation pour 1 ligne.

### Imputations appliquées

| Valeur imputée | Lignes |
|---|---|
| hebdomadaire | 434 |
| annuel | 54 |
| **Total** | **488** |

Les imputations viennent du rang pour 209 lignes, du volume borné ou de l'échelle hebdomadaire pour 155 lignes, de la base explicite pour 60 lignes, de la période du seuil pour 53 lignes, de la tournure annuelle en citation pour 10 lignes et du contingent annuel pour 1 ligne.

### Valeurs finales

| Période de décompte | Mentions |
|---|---|
| hebdomadaire | 1 014 |
| annuel | 405 |
| mensuel | 63 |
| semestriel | 4 |
| non renseignée (ambiguë) | 1 043 |
| **Total** | **2 529** |

### File de relecture manuelle

| Raison | Lignes |
|---|---|
| aucune valeur de rang ou de volume | 977 |
| trimestriel non confirmé | 38 |
| volume seul, pas encore traité | 15 |
| rang copié depuis le volume | 7 |
| rang inférieur à 15 heures | 3 |
| volume hors bande hebdomadaire (R4d) | 2 |
| copie indéterminée | 1 |
| **Total** | **1 043** |

## Étape 15 — Drop des majorations non-HS sans valeur (approuvée le 2026-12-11)

**Contexte** : `application_globale` vaut `True` lorsque la majoration est à plat, sans palier, et s'applique quelle que soit la quantité d'heures déjà réalisées (« majorées à 25 % ») ; `False` lorsque le taux est conditionnel. Un examen des lignes sans valeur à taux conditionnel a révélé des majorations qui ne comptent pas d'heures supplémentaires : primes d'horaire particulier (bande horaire, nuit, week-end, jour férié, prime de poste), jours excédentaires d'un forfait en jours, heures complémentaires de temps partiel, et rappels généraux d'horaire.

**Décision** : ces mentions ne sont pas des paliers de décompte d'heures supplémentaires ; elles sont sorties du dataset. Nouvelle étape `drop_non_overtime_premiums`, placée avant `add_periode_decompte`. Une ligne est droppée si elle n'a aucune valeur (ni rang, ni volume), si sa citation matche un motif de prime non-HS, et si elle ne mentionne aucune heure supplémentaire (le mot « supplémentaires » quelque part dans la citation, ou un match de `PATTERN_OVERTIME` : « heures supplémentaires », « HS », « h supp », « temps supplémentaire »). Les lignes avec palier ne sont jamais touchées, et une mention qui couvre à la fois heures complémentaires et supplémentaires est conservée.

**Motifs de prime non-HS** (`PATTERN_NON_OVERTIME`) : bande horaire (« entre 22 heures et 5 heures », « de minuit à 6 heures », « minuit »), nuit (« nocturne », « de nuit »), week-end ou jour férié (« week-end », « jour férié », « samedi », « dimanche »), prime de poste (« poste majoré », « demande de poste »), forfait en jours (« forfait jour(s) », « 1/22ᵉ », « 1/26ᵉ », « journée travaillée », « salaire journalier »), temps partiel (« heures complémentaires », « temps partiel »).

**Audit** : les 114 lignes droppées sur 2018–2025 ont été relues ligne à ligne ; aucune n'est une heure supplémentaire. Les schémas à double taux (« 25 %, ou 10 % pour les salariés à temps partiel ») sont tranchés ligne par ligne sur la citation de chaque ligne : la ligne 25 % sans mention de temps partiel est conservée, la ligne 10 % est droppée.

### Résultat (2018)

| Statut | Lignes |
|---|---|
| conservé | 937 |
| corrigé | 60 |
| imputé | 488 |
| ambigu | 1 035 |
| **Total des mentions** | **2 520** |

9 lignes sont droppées en 2018 : 8 ambigües et 1 conservée (T04418000701, forfait en jours : « chaque journée travaillée en sus du forfait contractuel sera majorée de 10 % », valeur LLM `annuel`). Sur 2018–2025 : 114 lignes (9, 8, 11, 19, 12, 10, 24, 11 par année).

### Valeurs finales

| Période de décompte | Mentions |
|---|---|
| hebdomadaire | 1 014 |
| annuel | 404 |
| mensuel | 63 |
| semestriel | 4 |
| non renseignée (ambiguë) | 1 035 |
| **Total** | **2 520** |

### File de relecture manuelle

| Raison | Lignes |
|---|---|
| aucune valeur de rang ou de volume | 969 |
| trimestriel non confirmé | 38 |
| volume seul, pas encore traité | 15 |
| rang copié depuis le volume | 7 |
| rang inférieur à 15 heures | 3 |
| volume hors bande hebdomadaire (R4d) | 2 |
| copie indéterminée | 1 |
| **Total** | **1 035** |

## Étape 16 — Normalisation des unités de majoration (U1/U2, approuvée le 2026-12-11)

**Contexte** : un taux de majoration **total** (« 125 % du taux horaire », « payées à 150 % », « les heures sont doublées ») est la rémunération complète exprimée en part du taux de base — c'est un coefficient (×1,25), pas un pourcentage d'appoint. L'LLM enregistre ces taux dans `taux_valeur` avec leur écriture source (`125`, `150`, `200`) et `type_majoration = "pourcentage"`. Un second défaut typé, même sémantique : les totaux écrits en décimal (« 1,25 % ») sont saisis avec la valeur juste (`1.25`) mais le type `pourcentage` au lieu de `coefficient`.

**Audit** : un scan sur les huit années de toutes les lignes brutes avec `taux_valeur > 100` (831 lignes au final) et une relecture des citations : toutes sont des taux totaux (« 125 % du taux horaire », « majorées de 50 % » ne se présente jamais sous la forme « majorées **de** 125 % » ; « doublées » = 200 ; « 1 h 15 de repos par heure » = 133). Aucune majoration d'appoint réelle n'excède 100, le seuil est donc sûr. Les 7 lignes déjà typées `coefficient` mais > 100 (115, 125×2, 127, 150, 200×2) sont le même cas : valeur enregistrée en pourcentage, type déjà juste.

**Décision U1** : une ligne avec `taux_valeur > 100` (strict) et `type_majoration` dans {`pourcentage`, `coefficient`} reçoit `taux_valeur /= 100` et `type_majoration = "coefficient"`. Deux exclusions :
- `forfait_euro` est exclu — ses valeurs (200, 382,70, 600, 720) sont des montants en euros, pas des parts de taux ;
- `taux_valeur == 100` est laissé tel quel — ambigü sans relecture de la citation (« majorées **de** 100 % » double le taux de base ; « payées **à** 100 % » le conserve).

**Décision U2** : une ligne avec `1 < taux_valeur ≤ 2` et `type_majoration = "pourcentage"` reçoit `type_majoration = "coefficient"` (valeur inchangée : c'est le total écrit en décimal, la valeur est déjà bonne).

**Implémentation** : nouvelle étape `normalize_majoration_units`, placée après `drop_non_overtime_premiums` et avant `add_periode_decompte` (l'unité du taux n'influence pas la période de décompte).

**Note** : le drop des paliers de valeur non-HS (B2 : nuit, forfait en euros, dimanche/férié, créneaux horaires, COR, repos TRM — 27 paliers sur 13 références en 2018) a été audité et sa sortie du dataset **annulée** : ces paliers sont conservés.

### Résultat (2018)

| Statut | Lignes |
|---|---|
| U1 (taux rééchelonné + retypé) | 85 |
| U2 (retypage seul) | 0 |
| **Total** | **85** |

Répartition U1 2018 : 125 × 51 (dont 1 déjà `coefficient`), 150 × 24, 110 × 4, 120 × 2, 133 × 1, 166 × 2, 200 × 1. Valeurs finales : 1,1 / 1,2 / 1,25 / 1,33 / 1,5 / 1,66 / 2,0, toutes `coefficient`.

### Résultat (2018–2025)

| Année | U1 | U2 |
|---|---|---|
| 2018 | 85 | 0 |
| 2019 | 79 | 0 |
| 2020 | 123 | 2 |
| 2021 | 105 | 4 |
| 2022 | 131 | 0 |
| 2023 | 107 | 1 |
| 2024 | 89 | 0 |
| 2025 | 112 | 5 |
| **Total** | **831** | **12** |

Valeurs U1 après rééchelonnement : 1,25 × 409 (dont 2 déjà `coefficient`), 1,5 × 266 (dont 1), 2,0 × 38 (dont 2), 1,1 × 40, 1,33 × 8, 1,2 × 8, 1,35 × 8, 1,15 × 7 (dont 1), 1,3 × 7, 1,75 × 7, 1,4 × 6, 2,25 × 6, 2,5 × 5, 1,6 × 4, 1,12 × 2, 1,66 × 2, 1,18 / 1,27 / 1,4285 / 1,45 / 1,62 / 2,75 / 3,0 / 5,0 × 1 chacune. U2 : 1,25 × 6, 1,5 × 5, 2,0 × 1 (retypage seul).

### Vérification

A/B sur 2018 (patch identité de `normalize_majoration_units` contre le pipeline réel) : seules `taux_valeur` (85 lignes) et `type_majoration` (84 lignes) diffèrent, aucune autre colonne, aucune ligne ajoutée ou retirée.

## Étape 17 — Drop des mentions RCC en in natura (décision LLM, approuvée le 2026-12-14)

**Contexte** : certaines mentions prévoient pour les heures supplémentaires une contrepartie exclusivement en temps de repos (repos compensateur de remplacement, contrepartie obligatoire en repos, récupération) plutôt qu'un paiement majoré. Ces mentions ne comptent pas de majoration pécuniaire et sortent du dataset. La discrimination in natura / pécuniaire par regex est abandonnée (trop d'ambiguïtés sur les boilerplates « outre aux majorations légales, à une COR ») ; la décision est prise par un LLM, mention par mention, par vote à majorité sur 3 passes indépendantes (le modèle n'est pas déterministe à température 0 : sans vote, ~0,6 % des citations frontales basculaient entre deux runs).

**Pré-filtre** : une mention est candidate si sa `citation_exacte` matche le marqueur RCC (« repos compensat… », « repos de remplacement », « contrepartie (obligatoire) en repos », « récupération en/sous forme de repos »). Les candidates sont dédoublonnées par (reference, citation_exacte) : 2 306 mentions sur 2018–2025, envoyées par lots de 10 à l'LLM (234 lots, soit 702 appels sur 3 passes). Les ~16 000 mentions sans marqueur RCC ne sont jamais soumises à l'LLM.

**Décision** : l'LLM qualifie chaque candidate (modèle `qwen4-35b-moe`, température 0, sortie structurée avec justification d'au plus 25 mots) :
- `in_natura` : contrepartie uniquement en temps de repos, y compris avec taux du repos (« RCC majoré de 25 % », « 1 h majorée à 25 % = 1 h 15 de repos », majoration légale utilisée pour déterminer la durée du repos) → **droppée** ;
- `pecuniaire` : référence à un paiement, une majoration salariale, un montant → conservée ;
- `dual_substitution` : choix paiement/repos, ou repos substitué au paiement, ou boilerplate « outre aux majorations légales, à une COR » → conservée ;
- **vote** : chaque lot est soumis 3 fois à l'LLM (passes indépendantes) ; la décision est la majorité (2 ou 3 votes identiques) ;
- échec de lot après 3 retries → l'année n'est pas écrite ; moins de 2 votes valides pour une candidate (échec de parse) → conservée sans étiquette (on ne drop jamais par défaut) ; vote partagé (3 labels distincts) → conservée en `dual_substitution` (raison « vote partagé ») ;
- une référence sans aucune mention restante après le drop (toutes ses mentions étaient des RCC in natura) est conservée dans le dataset avec `nature = "aucune_mention"`, comme un document sans mention extraite.

**Implémentation** : `rcc_decision.py` (prompts dans `prompts/rcc_decision/`), dernière étape de `process_year`. Traçabilité MLflow : expérience `postprocess-rcc-<année>`, un run par lot par passe (`rcc-batch-<année>-<i>-p<passe>`, 3 passes par lot). Cache des décisions sur S3 `s3://mateomorin/legifrance/extraction/majoration/post_processing/llm_cache/year=<année>/rcc_decisions.parquet` : lu à chaque run, écrit uniquement avec `--write`.

**Audit** : A/B sur les 8 années contre l'audit regex initial (ensemble A : 379 citations jugées in natura, ensemble B : 19 jugées keep par dual/substitution). Relecture citation par citation de tous les désaccords avec la justification LLM :
- 282 citations A confirmées droppées par le LLM ;
- 97 citations A conservées par le LLM : toutes des boilerplates qui référencent explicitement la majoration pécuniaire (« outre aux majorations légales, à une COR », « soit en salaire, soit RCR ») — le regex les classait A à tort ; le keep est correct ;
- 141 citations droppées par le LLM et absentes de A : in natura à taux du repos (« 1 h majorée à 25 % = 1 h 15 de repos ») que le regex conservait à tort ;
- 7 citations B droppées par le LLM : des substitutions d'heures→repos pures (« compensées par un RCR », sans référence au paiement) — le marqueur regex B (« remplacées par un repos ») était un faux déclencheur ; le drop est correct ;
- sous le vote 3 passes, 7 citations de l'ensemble audité basculent (5 A, 2 B) et 12 des 141 nouveaux drops sont échangés : des cas bordurs (citations fragmentaires, « prioritairement », « possibilité d'opter pour un RCC »), sans erreur systématique.

### Résultat (2018–2025)

| Année | Candidats | in_natura (droppées) | pecuniaire | dual_substitution | Orphelines | Lignes finales |
|---|---|---|---|---|---|---|
| 2018 | 201 | 46 | 6 | 149 | 25 | 3 028 |
| 2019 | 231 | 36 | 6 | 189 | 19 | 4 489 |
| 2020 | 249 | 39 | 12 | 198 | 17 | 4 343 |
| 2021 | 276 | 44 | 11 | 221 | 22 | 4 821 |
| 2022 | 296 | 68 | 10 | 218 | 24 | 5 192 |
| 2023 | 408 | 72 | 69 | 267 | 21 | 5 807 |
| 2024 | 346 | 62 | 51 | 233 | 32 | 5 880 |
| 2025 | 299 | 56 | 39 | 204 | 20 | 5 664 |
| **Total** | **2 306** | **423** | **204** | **1 679** | **180** | **39 224** |

Impact net sur le dataset : 592 lignes de mentions in natura retirées, 180 orphelines réajoutées, soit 39 636 → 39 224 lignes (−412).

### Nouvelle colonne

`rcc_compensation_mode` : la décision LLM des candidates conservées (`pecuniaire` ou `dual_substitution`), NaN sur toutes les autres lignes. Les candidates `in_natura` sont retirées du dataset.

## Étape 18 — Sortie de la file de relecture des mentions sans valeur (approuvée le 2026-12-14)

**Contexte** : 10 688 mentions sur 2018–2025 (91,5 % de la file de relecture) n'ont ni valeur de rang ni de volume et pas de valeur LLM : leur période est structurellement indéterminable, la relecture ne peut rien y changer.

**Décision** : ces mentions reçoivent un statut dédié `sans_valeur` (`periode_decompte_source = "sans_valeur"`). Elles restent dans le dataset (taux et citation restent exploitables) mais sortent de la file de relecture manuelle (`periode_decompte_statut == "ambigu"`), qui passe de 11 687 à 999 lignes sur 2018–2025 — et à 984 une fois le drop RCC de l'étape 17 appliqué (les mentions in natura retirées comprenaient des lignes ambigu).

## Étape 19 — Période de décompte nommée dans la citation (règle texte, approuvée le 2026-12-15)

**Contexte** : l'audit des 551 lignes `trimestriel_non_confirme` (plus gros morceau de la file de relecture, 56 %) montre que la valeur `trimestriel` du LLM est souvent le pis-aller d'une période de référence **pluri-hebdomadaire** (« sur 4 semaines », « quatorzaine », « 13 semaines ») qui n'existe pas dans le vocabulaire des périodes (hebdomadaire / mensuel / trimestriel / semestriel / annuel), ou un trimestre réel non confirmé par aucun signal numérique. La citation elle-même nomme dans la plupart des cas la période qu'aucune règle n'a pu vérifier.

**Décision** : une ligne que aucune règle ne détermine, et qui n'est ni `conserve` ni `sans_valeur` (c'est-à-dire qui resterait en file de relecture), prend comme dernier recours la période nommée par sa propre citation, dans l'ordre :

1. **Compte « N semaine(s) »** (N = 1…13, 26, chiffres ou mots français, singulier inclus — les documents d'origine contiennent des fautes du type « 4 semaine ») :
   - N unique dans la citation (il peut apparaître plusieurs fois, toujours le même N) → valeur : `1` → `hebdomadaire`, `12` → `trimestriel` (le trimestre légal de 420 h), `26` → `semestriel` (cohérent avec le seuil 910 h de l'étape 11), tout autre N garde sa tournure (`2 semaines`, `4 semaines`, …, `13 semaines` — 13 n'est pas déclaré trimestriel) ;
   - plusieurs N distincts dans la citation, y compris les fourchettes « 10 ou 12 semaines », « de 4 à 5 semaines » → la ligne reste en file de relecture ;
2. **Sans aucun N, mots de période** : `trimestre*` → `trimestriel`, `quadrimestre*` → `quadrimestre` (nouvelle valeur), `quatorzaine` → `2 semaines`, « 6 mois » → `semestriel`, « par/chaque mois » → `mensuel` ; deux mots différents → file de relecture ;
3. **Aucun signal** → la ligne reste en file de relecture et `periode_decompte` reste vide (point 0 : une période indéterminée d'une mention sans volume ni rang ne prend jamais de valeur).

Les lignes dont la valeur LLM est déjà conservée (`conserve`, valeurs autres que `trimestriel`) et les lignes `sans_valeur` ne sont pas touchées : le texte ne remplace jamais un signal existant. Statuts dérivés comme partout : valeur LLM confirmée par le texte → `conserve`, valeur LLM contredite → `corrige`, sans valeur LLM → `impute` ; dans tous les cas `periode_decompte_source = "texte"`.

**Vocabulaire** : `periode_decompte` s'enrichit des valeurs `2 semaines`…`13 semaines` (sauf 12) et `quadrimestre`, en plus des cinq périodes existantes. À signaler aux consommateurs de la sortie.

### Résultat (2018–2025)

264 lignes sortent de la file : 234 `trimestriel_non_confirme`, 16 `volume_non_traite`, 10 `copie_indeterminee`, 4 `rang_hors_bande`. Statuts : 76 `conserve` (le texte confirme le `trimestriel` du LLM), 168 `corrige` (le texte contredit le LLM, le plus souvent un « trimestriel » qui était en réalité un cycle de 2 à 5 semaines), 20 `impute` (pas de valeur LLM).

| Valeur assignée | Lignes | | Valeur assignée | Lignes |
|---|---|---|---|---|
| trimestriel | 75 | | 8 semaines | 6 |
| 2 semaines | 61 | | 5 semaines | 5 |
| 4 semaines | 58 | | hebdomadaire | 3 |
| mensuel | 13 | | 6 semaines | 3 |
| quadrimestre | 12 | | 10 semaines | 1 |
| 13 semaines | 12 | | semestriel | 9 |

File de relecture par année, avant → après :

| Année | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | Total |
|---|---|---|---|---|---|---|---|---|---|
| Avant | 63 | 88 | 110 | 138 | 166 | 149 | 145 | 125 | 984 |
| Après | 50 | 65 | 79 | 101 | 119 | 103 | 109 | 94 | **720** |

Le nombre de lignes finales est inchangé (39 224) : la règle ne fait que combler `periode_decompte` sur des lignes déjà présentes.

## Étape 20 — Période partagée du barème et valorisation LLM des rappels (approuvée le 2026-12-15)

**Contexte** : la file de relecture (720 lignes après l'étape 19, dont 542 avec un volume) est dominée par des paliers d'une même mention dont la période de référence est pourtant identifiable par le barème : les paliers d'une mention (même référence + citation) comptent sur la même période de référence. Trois leviers ont été mesurés sur la file avant implémentation : la paire légale 8/9 et sa doublure 16/17 déterminent la période de toute la mention ; un palier indéterminé hérite de la période de ses paliers frères résolus par règle numérique quand le barème est continu et ne porte pas plus de deux taux (74/78 candidats avaient un barème vérifié sans trou) ; une mention `rappel` (rappel d'une règle existante) valorise la période que le LLM a lue dans cette règle.

**Décision** : ces leviers s'appliquent aux lignes que aucune règle ne détermine (ni `conserve`, ni `sans_valeur`) :

1. **Paire légale 8/9** : la mention porte un palier `1–8` et un palier ouvert `9+` → tous ses paliers indéterminés sont `hebdomadaire` (l'échelle légale L.3121-23) ;
2. **Paire 16/17** (l'échelle légale doublée) : un palier `1–16` et un palier ouvert `17+` → `2 semaines` ;
3. **Héritage du palier frère** : les paliers résolus par une règle d'une même mention s'accordent sur une unique période, le barème ne porte pas plus de deux taux distincts et forme une échelle continue (paliers ouverts compris, pas de trou) → les paliers indéterminés héritent de cette période. Deux exclusions constatées : `T08919000455` (deux échelles distinctes dans la même citation, trou du barème) et `T03319002625` (dont le palier 221–300 a une inférence « annuel » de la chaîne annuelle en contradiction avec la paire hebdo) restent en file.

En dernier recours, une mention `rappel` indéterminée qui porte une valeur LLM la finalise en `conserve` (`periode_decompte_source = "llm"`). Les leviers 1–3 posent `periode_decompte_source = "bareme"`. La paire légale prime sur la valeur LLM d'un `rappel`. Sans valeur LLM, un `rappel` reste en file, vide.

**Vocabulaire** : aucun nouveau terme de période n'est introduit (hebdomadaire, 2 semaines, mensuel, annuel déjà présents).

### Résultat (2018–2025)

181 lignes sortent de la file : 162 `bareme` (paire 8/9 → hebdomadaire 53, paire 16/17 → 2 semaines 34, héritage du palier frère → hebdomadaire 66 / mensuel 6 / annuel 3) et 19 `llm` (rappel en `conserve` : trimestriel 16, hebdomadaire 3). Statuts : 20 `conserve`, 95 `corrige`, 66 `impute`. Zéro retour en ambigu, `sans_valeur` inchangé (10 516).

File de relecture par année, avant → après :

| Année | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | Total |
|---|---|---|---|---|---|---|---|---|---|
| Avant | 50 | 65 | 79 | 101 | 119 | 103 | 109 | 94 | 720 |
| Après | 37 | 50 | 65 | 75 | 89 | 71 | 81 | 71 | **539** |

Le nombre de lignes finales est inchangé (39 224) : les leviers ne font que combler `periode_decompte` sur des lignes déjà présentes. Il reste 8 `rappel` en file (sans valeur LLM, vides).

## Étape 21 — Triage des volumes `(1, ∞)` de la file de relecture (approuvé le 2026-12-16)

**Contexte** : la file de relecture (539 lignes après l'étape 20) contient 394 lignes avec un volume, dont 112 portent le volume `(1, ∞)` : le « 1 » est l'unité du taux horaire, pas une borne de palier. La période de référence n'y est donc lisible par aucune règle numérique. L'analyse de ces 112 citations montre qu'elles ne relèvent que de trois cas : un contingent ou quota **annuel** explicite, une règle de **forfait jours** (hors du périmètre des heures supplémentaires au sens horaire), et le reste — des règles ponctuelles à faible généralité (déclencheurs particuliers, périmètres de catégorie, taux globaux sans période) qui ne justifient pas de relecture manuelle. Les 891 autres lignes à volume 1 déjà résolues (hors file) ne sont pas touchées : les règles ci-dessous ne s'appliquent qu'aux lignes de la file.

**Décision** : pour les lignes de la file au volume `(1, ∞)` (statut `ambigu`), dans l'ordre :

1. **Contingent/quota annuel** : la citation contient « contingent » ou « quota » **et** « annuel » → `periode_decompte = annuel`, `periode_decompte_source = "contingent_annuel"` (dans `add_periode_decompte`, après le dernier recours `rappel`). Statut dérivé : `impute` sans valeur LLM, `corrige` si le LLM disait `trimestriel`.
2. **Forfait jours** (hors champ) : la citation contient « forfait » **et** « jour/journée » → la ligne est **supprimée** du dataset (nouvelle fonction `triage_volume1`, appelée après le drop RCC) ; une référence dont toutes les mentions sont supprimées est conservée comme document sans mention (`aucune_mention`), comme dans l'étape 17.
3. **Bruit** : toute autre ligne → `periode_decompte` restant vide, nouveau statut `bruit_volume_1` (et `periode_decompte_source = "bruit_volume_1"`), donc **hors file de relecture**. C'est un statut distinct de `sans_valeur`, qui par définition ne s'applique qu'aux mentions sans rang, sans volume et sans valeur LLM : ces lignes portent bien un volume.

La règle 1 prime sur la règle 2 (un contingent annuel mentionnant un forfait jours reste `annuel` et n'est pas supprimée). Les lignes déjà résolues (statut autre que `ambigu`) ne sont jamais touchées, quel que soit leur volume.

**Vocabulaire** : nouveau statut `bruit_volume_1` dans `periode_decompte_statut`/`periode_decompte_source`. À signaler aux consommateurs de la sortie.

### Résultat (2018–2025)

Les 112 lignes de la file au volume `(1, ∞)` sortent toutes de la relecture :

- **Règle 1** : 3 lignes → `annuel` (`T08620000960` « quota annuel de 160 heures » et `T02621003089` « contingent annuel de branche de 70 heures » en `impute` ; `T04425065843` en `corrige`, le LLM disait `trimestriel`).
- **Règle 2** : 7 lignes forfait jours supprimées (`T01318001597`, `T01425061840`, `T01725062001`, `T03322010180`, `T06225063825`, `T06923060456`, `T07722007545`) ; 4 références orphelines conservées en `aucune_mention` (`T01318001597`, `T01425061840`, `T03322010180`, `T06923060456`).
- **Règle 3** : 102 lignes → `bruit_volume_1`, `periode_decompte` vide.

Aucune des 112 lignes n'est candidate RCC (0 `in_natura`) : le nombre de candidats RCC est inchangé (2 306), comme `sans_valeur` (10 516), `conserve` (13 615) et le reste de la file — zéro retour en `ambigu`. Lignes finales : 39 224 → **39 221** (−7 suppressions, +4 documents sans mention).

File de relecture par année, avant → après :

| Année | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | Total |
|---|---|---|---|---|---|---|---|---|---|
| Avant | 37 | 50 | 65 | 75 | 89 | 71 | 81 | 71 | 539 |
| Après | 28 | 39 | 50 | 54 | 79 | 51 | 65 | 61 | **427** |

## Étape 22 — Sortie de file des `trimestriel_non_confirme` (approuvée le 2026-12-16)

**Contexte** : la file de relecture (427 lignes après l'étape 21) est dominée par `trimestriel_non_confirme` : 192 lignes (45 %), les lignes dont le LLM a lu `trimestriel` et qu'aucune règle n'a confirmée. L'analyse de ces 192 lignes montre que la plupart portent un signal qui fixe la période : 69 n'ont ni rang, ni volume (la valeur `trimestriel` n'est adossée à aucun palier) ; les 123 restantes ont un rang et/ou un volume, et dans 76 cas leur propre palier — ou la citation sur laquelle il repose — écarte le `trimestriel` incertain : le point de départ du palier tombe dans une bande correspondant à un trimestre ou un quadrimestre réel, le volume seul borne un trimestre ou une année, la citation nomme un cycle de N semaines dont le palier porte le seuil, ou nomme directement la période.

Contrainte d'usage : l'extraction de la période par formules (« 8 × 4 semaines », « heures × 4 × 4,33 ») est exclue comme trop incertaine. Les bandes ci-dessous sont un signal numérique indépendant (le point de départ du palier), pas une formule réécrite de la citation.

**Décision** : périmètre = la ligne que aucune règle ne détermine, dont le LLM a lu `trimestriel` et qui porte un rang ou un volume ; les `rappel` (étape 20) sont laissés à leur règle. Dans `add_periode_decompte`, entre la règle texte (étape 19) et la période partagée du barème (étape 20) ; le premier signal qui fixe la période l'emporte, dans l'ordre : bandes, texte, cycle.

1. **Sans valeur** : les lignes sans rang ni volume sortent de la file en `sans_valeur` (valeur vide, source `trimestriel_non_confirme`) : un `trimestriel` sans aucun palier n'est pas une période à relire.
2. **Bandes du point de départ du palier** — base = rang de début − volume de début (rang − 1 sans volume) :
   - base dans [419, 560] (et fin de palier ≤ 599 si bornée) → `trimestriel`, `source = "bande_rang"` ;
   - base dans [605, 747] (et fin ≤ 799 si bornée) → `quadrimestre`, `source = "bande_rang"` ;
   - palier sans rang : volume de début dans [420, 559] (fin ≤ 559 si bornée) → `trimestriel` ; dans [1400, 1974] (fin ≤ 1974 si bornée) → `annuel` ; `source = "bande_volume"`.

   Ces bandes ne chevauchent pas les règles volume R4 existantes (qui exigent une valeur LLM nulle, `hebdomadaire` ou `mensuel`) — c'est pourquoi ces lignes restaient en file.
3. **Période nommée dans la citation** (`source = "texte"`, réutilisé), dans l'ordre : « se fera/fait au mois le mois » → `mensuel` ; « 17 ou 18 semaines » (chiffres ou « dix-sept/dix-huit ») → `quadrimestre` ; « semestre » → `semestriel` ; « 1607 heures » → `annuel` ; « 910 heures » → `semestriel` ; fenêtre « 1er X au 31 Y » → nombre de mois (3 → `trimestriel`, 4 → `quadrimestre`, 6 → `semestriel`, 12 → `annuel`).
4. **Cycle de semaines ancré sur le palier** (`source = "cycle_semaines"`), dans l'ordre :
   - « X heures (base N semaines) » / « X heures pour/sur un cycle de N semaines » avec une borne du palier à X ;
   - « cycle soit X heures » avec X = N × 35 (2 ≤ N ≤ 6) et le rang à X + 1 ;
   - « au-delà de X heures » avec X = N × 35 (2 ≤ N ≤ 6) et le rang dans [X + 1, X + 49] — si plusieurs seuils atteignent le palier, le plus proche (le plus grand X) l'ancre ;
   - « cycle de N semaines » dans le texte avec (rang − 1) // 35 = N (2 ≤ N ≤ 6).

   → valeur `N semaines`.
5. **Drop des paliers « à la journée »** : extension du drop des bas rangs de l'étape 12 — un palier dont la citation déclare la majoration « à la journée » / « de la journée » avec un rang < 24 est supprimé du dataset.

Statuts dérivés comme partout : le `trimestriel` du LLM confirmé par la période résolue → `conserve` (bandes trimestrielles), contredit → `corrige`.

**Sécurité du barème** : une ligne résolue peut ancrer la période partagée de sa mention (étape 20). Vérifié sur les citations mixtes (plusieurs périodes dans la même citation) : des paliers ancrés sur des périodes différentes bloquent le partage, et les paliers sans signal propre restent en file — c'est le cas de `T01424061405` (« au-delà de 140 heures sur la période de référence de 4 semaines civiles… au-delà de 175 heures… de 5 semaines civiles… au-delà de 43/44 heures hebdomadaires ») : les paliers 141 et 176 sont résolus chacun sur leur période (`4 semaines`, `5 semaines`), les paliers hebdomadaires 44/45 restent en file.

**Vocabulaire** : trois nouvelles sources `bande_rang`, `bande_volume`, `cycle_semaines` dans `periode_decompte_source`. Aucune valeur de période nouvelle (`quadrimestre` et `N semaines` existent depuis l'étape 19).

### Résultat (2018–2025)

145 des 192 `trimestriel_non_confirme` sortent de la file, plus 2 lignes `copie_indeterminee` de `T01424061405` (valeur LLM `trimestriel` masquée par le statut de copie) résolues par le cycle :

- **Sans valeur** : 69 lignes → `sans_valeur` (valeur vide).
- **Bandes** : 34 lignes — 24 en rang (13 `trimestriel` en `conserve`, 11 `quadrimestre` en `corrige`), 10 en volume (3 `trimestriel` en `conserve`, 7 `annuel` en `corrige`).
- **Cycle** : 29 lignes en `corrige` → `2 semaines` (11), `3 semaines` (7), `4 semaines` (8), `5 semaines` (3), dont les 2 lignes de `T01424061405` (palier 141 → `4 semaines`, palier 176 → `5 semaines`, seuil le plus proche).
- **Texte** : 11 lignes en `corrige` → `semestriel` (4), `mensuel` (3), `annuel` (2), `quadrimestre` (2).
- **Drop** : 2 lignes de `T07522046320` supprimées — « Le décompte des heures supplémentaires s'apprécie à la journée de la façon suivante : la 8ème et la 9ème heure de la journée sont majorées de 25 % ; au-delà de la 9ème heure de la journée… ».

Le drop « à la journée » attrape aussi 2 lignes de `T07520026772` (2018, en file comme `rang_sous_15`) : « majoration de 25 % pour la 8ème, 9ème heure de la journée. majoration de 50 % au-delà de la 9ème heure de la journée » — paliers journaux au même titre que `T07522046320`.

Les `rappel` dont la valeur LLM `trimestriel` était conservée (étape 20) ne sont pas revalorisés par cette étape.

**Invariants** : candidats RCC (2 306) et décisions `in_natura` (423) inchangés — les citations supprimées ne portent pas de marqueur RCC ; `aucune_mention` (6 269), `bruit_volume_1` (102) et `impute` (7 162) inchangés ; aucune ligne résolue avant cette étape ne revient en `ambigu` (les 145 modifications en place et les 4 suppressions partent toutes d'un état ambigu) ; `sans_valeur` 10 516 → **10 585** (+69). Lignes finales : 39 221 → **39 217** (−4).

File de relecture par année, avant → après :

| Année | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | Total |
|---|---|---|---|---|---|---|---|---|---|
| Avant | 28 | 39 | 50 | 54 | 79 | 51 | 65 | 61 | 427 |
| Après | 15 | 34 | 37 | 44 | 40 | 31 | 41 | 36 | **278** |

Les 47 lignes restantes (27 références) forment un résidu hétérogène : extractions par formule (« 8 × 4 » / « 8 × 5 », `T01718000083`, `T05419000914` — exclues par la contrainte sans formule), « bimestre » hors du vocabulaire des périodes (`T09422009265`, `T04523005575`), « 15 jours » (`T07524070223`), échelles multi-seuils (`T06724062240`/`T06724062243` — 6 lignes), base hors bandes (`T08122002127`, 350 h), pourcentage (`T04524061087`), 848 h avec « au mois le mois » dans un contexte non mensuel (`T03624060187`), et 17 autres références sans signal décisif (`A07520034375`, `T00624061236`, `T01422005444`/`T01422005445` (55 h), `T03324061950`, `T04725061071`, `T05625062824`, `T06018000059`, `T06322004382`, `T06719003175`, `T06922019833`, `T07523060069`, `T07524072425`, `T09223061908`, `T09424061666`, `T09524060967`, `T20A25060286`).

## Étape 23 — Sortie de file des volumes non traités (approuvée le 2026-12-18)

**Contexte** : la file de relecture (278 lignes après l'étape 22) contient 143 lignes de type `volume_non_traite` / `rang_copie` : des paliers à volume (compteur d'heures supp.) sans rang et sans valeur LLM, dont la période n'est lisible par aucune règle existante. L'analyse des 143 citations montre que la plupart portent un signal qui fixe la période : le seuil de déclenchement est mensuel ou annuel, la citation nomme explicitement la période (« mensuel », « annuel », « hebdomadaire »), ou le volume est physiquement incompatible avec une période autre que l'annuel (> 800 h).

**Sémantique volume vs rang** : un *volume* est un compteur d'heures supplémentaires (démarrant à 1) ; un *rang* est un numéro d'heure dans la période (au-dessus de la base légale : 36+ hebdo, 152+ mensuel, 1608+ annuel). Un volume > 800 h est forcément un rang annuel (1607 h supp./an est physiquement impossible). Un volume hebdo > 24 h est un rang hebdo (numéro d'heure dans la semaine, zone supp. 36–48).

**Décision** : nouvelle fonction `resolve_volume_queue`, appelée après `add_periode_decompte` et avant le drop RCC. Périmètre : lignes `ambigu` sans rang, avec volume, sans valeur LLM. Première règle qui matche l'emporte :

| # | Condition | Période | Source |
|---|---|---|---|
| R1 | `periode_seuil=mensuel` & vmax≤61 & ~contingent/annuel/31déc | mensuel | `vol_r1_seuil_mensuel` |
| R2 | vmax > 800 | annuel | `vol_r2_super_volume` |
| R3 | `seuil_declenchement` ≥ 1500 | annuel | `vol_r3_seuil_annuel` |
| R4 | cité « annuel/année/annualisation » & vmax ≥ 63 | annuel | `vol_r4_annuel_cite` |
| R5 | cité « mensuel/mois » & vmax ≤ 61 | mensuel | `vol_r5_mensuel_cite` |
| R6a | cité « hebdo/semaine » & vmax ≤ 24 | hebdomadaire | `vol_r6a_hebdo_volume` |
| R6b | cité « hebdo/semaine » & 24 < vmax ≤ 50 | hebdomadaire | `vol_r6b_hebdo_rang` |

Bornes physiques : 14 h/sem × 4,33 = 61 (max volume mensuel) ; 63 (borne inf. R4, gap 61–63 = zone morte) ; 24 (max volume hebdo) ; 50 (max rang hebdo) ; 152/208 (base/max mensuel) ; 1608 (base annuelle) ; 800 (seuil super-volume).

**Détection rang** (flag `est_rang` + `rang_type`, ne change pas la période) :

| Type | Condition |
|---|---|
| `rang_annuel` | vmin ≥ 1608 |
| `rang_mensuel` | vmin ∈ [152, 208] **ET** `\d+[èe](re\|m?e)?\s+heures?` **SANS** `suppl` après |
| `rang_hebdo` | vmin ∈ [36, 48] **ET** cité hebdo/semaine |

**Vocabulaire** : 7 nouvelles sources `vol_r1_*` … `vol_r6b_*` dans `periode_decompte_source` ; 2 nouvelles colonnes `est_rang` (bool) et `rang_type` (str) dans la sortie.

**Patterns de mots période** : les patterns `PATTERN_ANNUAL_WORD`, `PATTERN_MONTHLY_WORD`, `PATTERN_WEEKLY_WORD` utilisent des tiges avec `\w*` pour matcher les formes fléchies (« mensualisées », « hebdomadaire », « annualisation ») et non seulement les formes canoniques. Ils sont utilisés uniquement dans `resolve_volume_queue`.

### Résultat (2018–2025)

80 lignes sortent de la file (60 de la file totale, le reste étant des lignes déjà comptées dans d'autres sources) :

- **R1** : 17 lignes → `mensuel` (seuil mensuel, petit volume)
- **R2** : 5 lignes → `annuel` (super-volume > 800 h, rangs annuels)
- **R3** : 3 lignes → `annuel` (seuil ≥ 1500 h)
- **R4** : 14 lignes → `annuel` (cité « annuel », vmax ≥ 63)
- **R5** : 21 lignes → `mensuel` (cité « mensuel/mensualisées », vmax ≤ 61)
- **R6a** : 13 lignes → `hebdomadaire` (cité hebdo/semaine, volume ≤ 24 h)
- **R6b** : 7 lignes → `hebdomadaire` (cité hebdo/semaine, 24 < vmax ≤ 50, rangs)

Détection rang : 5 lignes flaggées — 3 `rang_mensuel` (T03324061302 « 161ème heure », T04422015361 « 184ème heure », T06225063824 « 188è heure »), 2 `rang_annuel` (T06621002386, T03025061360).

File de relecture par année, avant → après :

| Année | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | Total |
|---|---|---|---|---|---|---|---|---|---|
| Avant | 15 | 34 | 37 | 44 | 40 | 31 | 41 | 36 | 278 |
| Après | 11 | 21 | 29 | 25 | 30 | 22 | 23 | 18 | **179** |

### Étape 23b — Copie indéterminée : imputation par seuil (approuvée le 2026-12-18)

**Contexte** : 48 lignes `copie_indeterminee` — le LLM a mis le même nombre dans `rang` et `volume`, et aucune règle ne tranchait. L'analyse montre que 43/48 ont un `seuil_declenchement` renseigné, et que `rang_debut - seuil_declenchement ≤ 10` dans 39 cas : le palier est proche du seuil, donc il appartient à la période du seuil.

**Règle** : `copie_indeterminee` & `seuil_declenchement.notna()` & `periode_seuil.notna()` & `(rang_debut - seuil_declenchement) ≤ 10` → imputer `periode_seuil`. Source : `copie_seuil`.

**Résultat** : 39 lignes résolues (25 hebdo, 7 annuel, 6 mensuel, 1 contingent_annuel). Les 9 restantes ont soit diff > 10 (50, 70, 96), soit seuil NaN.
