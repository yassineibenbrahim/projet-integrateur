# Évaluation du détecteur lexical

Jeu de 9 messages fictifs. Les règles ont été écrites en connaissant ces phrases : le score mesure la cohérence du jeu, pas la performance sur un forum réel.

Un résultat marqué « plausible » est un procédé défendable au regard de la matrice, absent de l'or de référence. Il n'entre ni dans les faux positifs ni dans les vrais positifs.

## DIMA

- Précision : 1.000 (6 vrais positifs, 0 faux positifs)
- Rappel : 1.000 (0 faux négatifs)

| Message | Or | Détecté | Faux positifs | Manques | Plausibles |
| --- | --- | --- | --- | --- | --- |
| 1 | TE0424 | TE0424 | — | — | — |
| 2 | TE0422 | TE0231, TE0321, TE0422 | — | — | TE0231, TE0321 |
| 3 | TE0251 | TE0231, TE0251, TE0321 | — | — | TE0231, TE0321 |
| 4 | TE0211 | TE0211 | — | — | — |
| 5 | TE0321 | TE0321 | — | — | — |
| 6 | TE0231 | TE0132, TE0231 | — | — | TE0132 |
| 7 | — | — | — | — | — |
| 8 | — | — | — | — | — |
| 9 | — | — | — | — | — |

### Par technique

La précision et le rappel ignorent la colonne « plausibles ».

| Technique | VP | FP | FN | Plausibles | Précision | Rappel |
| --- | --- | --- | --- | --- | --- | --- |
| TE0132 | 0 | 0 | 0 | 1 | — | — |
| TE0211 | 1 | 0 | 0 | 0 | 1.00 | 1.00 |
| TE0231 | 1 | 0 | 0 | 2 | 1.00 | 1.00 |
| TE0251 | 1 | 0 | 0 | 0 | 1.00 | 1.00 |
| TE0321 | 1 | 0 | 0 | 2 | 1.00 | 1.00 |
| TE0422 | 1 | 0 | 0 | 0 | 1.00 | 1.00 |
| TE0424 | 1 | 0 | 0 | 0 | 1.00 | 1.00 |

Techniques de la sélection sans aucun déclenchement sur ce jeu : TE0414, TE0423, TE0212, TE0222, TE0314, TE0241, TE0413.


### Faux positifs DIMA

- aucun


### Faux négatifs DIMA

- aucun


## Étiquettes hors DIMA

- Précision : 1.000 (10 vrais positifs, 0 faux positifs)
- Rappel : 1.000 (0 faux négatifs)

| Message | Or | Détecté | Faux positifs | Manques | Plausibles |
| --- | --- | --- | --- | --- | --- |
| 1 | — | — | — | — | — |
| 2 | WOMEN_BLAME | WOMEN_BLAME | — | — | — |
| 3 | AWAKENING_CUE, WOMEN_BLAME | AWAKENING_CUE, WOMEN_BLAME | — | — | — |
| 4 | — | — | — | — | — |
| 5 | AWAKENING_CUE, HIER_ALPHA_BETA, LONELINESS_LEVER, OVERGENERALISATION, SHAME_FAULT | AWAKENING_CUE, HIER_ALPHA_BETA, LONELINESS_LEVER, OVERGENERALISATION, SHAME_FAULT | — | — | — |
| 6 | OVERGENERALISATION, VICTIM_MEN | OVERGENERALISATION, VICTIM_MEN, WOMEN_BLAME | — | — | WOMEN_BLAME |
| 7 | — | — | — | — | — |
| 8 | — | — | — | — | — |
| 9 | — | — | — | — | — |

### Faux positifs hors DIMA

- aucun


## Phrases proches non couvertes

Ces quatre phrases visent le même procédé que le jeu principal, avec d'autres mots. Elles ne comptent pas dans la précision ni le rappel.

- s1 (non détecté, espoir TE0424) : Rareté sans chiffre ni mot « places ». Détecté : —.
- s2 (non détecté, espoir TE0422) : Appel à l'autorité sans « docteur » ni « c'est scientifique ». Détecté : —.
- s3 (non détecté, espoir TE0251) : Consensus implicite sans « tout le monde sait ». Détecté : —.
- s4 (non détecté, espoir TE0211) : Lien causal suggéré sans « lié » ni « augmenté ». Détecté : —.
