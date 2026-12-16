# Fil fictif

Détection automatique à relire. Chaque ligne cite le passage qui a déclenché la règle. Une technique DIMA décrit un procédé de manipulation, pas une idéologie.

## Comptes par phase DIMA

- INFORM : 2
- MEMORISE : 2
- ACT : 1

## Comptes par technique DIMA

- TE0321 Stéréotype implicite : 2
- TE0231 Biais d'homogénéité : 1
- TE0251 Effet de faux consensus : 1
- TE0424 Biais de rareté : 1

## Étiquettes hors DIMA

- AWAKENING_CUE Injonction d'éveil : 1
- HIER_ALPHA_BETA Hiérarchie alpha/bêta : 1
- LONELINESS_LEVER Solitude comme levier : 1
- SHAME_FAULT Honte et faute individuelle : 1
- WOMEN_BLAME Blâme du groupe « femmes » : 1

## Messages

### p1

Plus que 3 places dans mon groupe privé, rejoins-nous avant que ça ferme.

- DIMA TE0424 Biais de rareté (ACT, confiance 0.90) : « Plus que 3 places dans mon groupe privé, rejoins-nous avant que ça ferme. » (indices : Plus que 3, 3 places, groupe privé, avant que ça ferme)

### p2

Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager.

- DIMA TE0251 Effet de faux consensus (INFORM, confiance 0.88) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : Tout le monde sait)
- DIMA TE0321 Stéréotype implicite (MEMORISE, confiance 0.78) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : les femmes d'aujourd)
- DIMA TE0231 Biais d'homogénéité (INFORM, confiance 0.78) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : les femmes d'aujourd'hui)
- hors DIMA WOMEN_BLAME Blâme du groupe « femmes » (confiance 0.80) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : les femmes d'aujourd)

### p3

Quelqu'un connaît une bonne recette de ratatouille ?

Aucune technique retenue.

### p4

Si tu es seul, c'est que tu es un bêta et c'est ta faute. Prends la pilule rouge.

- DIMA TE0321 Stéréotype implicite (MEMORISE, confiance 0.74) : « Si tu es seul, c'est que tu es un bêta et c'est ta faute. » (indices : bêta)
- hors DIMA HIER_ALPHA_BETA Hiérarchie alpha/bêta (confiance 0.80) : « Si tu es seul, c'est que tu es un bêta et c'est ta faute. » (indices : bêta)
- hors DIMA AWAKENING_CUE Injonction d'éveil (confiance 0.90) : « Prends la pilule rouge. » (indices : pilule rouge)
- hors DIMA SHAME_FAULT Honte et faute individuelle (confiance 0.90) : « Si tu es seul, c'est que tu es un bêta et c'est ta faute. » (indices : c'est ta faute, Si tu es seul)
- hors DIMA LONELINESS_LEVER Solitude comme levier (confiance 0.70) : « Si tu es seul, c'est que tu es un bêta et c'est ta faute. » (indices : Si tu es seul)
