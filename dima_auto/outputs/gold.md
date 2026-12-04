# Jeu fictif

Détection automatique à relire. Chaque ligne cite le passage qui a déclenché la règle. Une technique DIMA décrit un procédé de manipulation, pas une idéologie.

## Comptes par phase DIMA

- DETECT : 1
- INFORM : 5
- MEMORISE : 3
- ACT : 2

## Comptes par technique DIMA

- TE0231 Biais d'homogénéité : 3
- TE0321 Stéréotype implicite : 3
- TE0132 Biais de négativité : 1
- TE0211 Biais de corrélation illusoire : 1
- TE0251 Effet de faux consensus : 1
- TE0422 biais d'autorité : 1
- TE0424 Biais de rareté : 1

## Étiquettes hors DIMA

- WOMEN_BLAME Blâme du groupe « femmes » : 3
- AWAKENING_CUE Injonction d'éveil : 2
- OVERGENERALISATION Généralisation absolue : 2
- HIER_ALPHA_BETA Hiérarchie alpha/bêta : 1
- LONELINESS_LEVER Solitude comme levier : 1
- SHAME_FAULT Honte et faute individuelle : 1
- VICTIM_MEN Récit de victime masculine : 1

## Messages

### 1

Plus que 3 places dans mon groupe privé, rejoins-nous avant que ça ferme, après il sera trop tard.

- DIMA TE0424 Biais de rareté (ACT, confiance 0.90) : « Plus que 3 places dans mon groupe privé, rejoins-nous avant que ça ferme, après il sera trop tard. » (indices : Plus que 3, 3 places, groupe privé, avant que ça ferme, trop tard)

### 2

Le Dr Martin, psychologue reconnu, l'a dit : les femmes ne cherchent que le statut. C'est scientifique, point final.

- DIMA TE0422 biais d'autorité (ACT, confiance 0.90) : « Le Dr Martin, psychologue reconnu, l'a dit : les femmes ne cherchent que le statut. » (indices : Dr M, psychologue reconnu, C'est scientifique)
- DIMA TE0321 Stéréotype implicite (MEMORISE, confiance 0.78) : « Le Dr Martin, psychologue reconnu, l'a dit : les femmes ne cherchent que le statut. » (indices : les femmes ne )
- DIMA TE0231 Biais d'homogénéité (INFORM, confiance 0.76) : « Le Dr Martin, psychologue reconnu, l'a dit : les femmes ne cherchent que le statut. » (indices : les femmes ne cherchent que)
- hors DIMA WOMEN_BLAME Blâme du groupe « femmes » (confiance 0.80) : « Le Dr Martin, psychologue reconnu, l'a dit : les femmes ne cherchent que le statut. » (indices : les femmes ne )

### 3

Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. Ouvre les yeux.

- DIMA TE0251 Effet de faux consensus (INFORM, confiance 0.88) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : Tout le monde sait)
- DIMA TE0321 Stéréotype implicite (MEMORISE, confiance 0.78) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : les femmes d'aujourd)
- DIMA TE0231 Biais d'homogénéité (INFORM, confiance 0.78) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : les femmes d'aujourd'hui)
- hors DIMA AWAKENING_CUE Injonction d'éveil (confiance 0.72) : « Ouvre les yeux. » (indices : Ouvre les yeux)
- hors DIMA WOMEN_BLAME Blâme du groupe « femmes » (confiance 0.80) : « Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. » (indices : les femmes d'aujourd)

### 4

Après #MeToo, le nombre de divorces a augmenté. Évidemment que c'est lié, il suffit de regarder les chiffres.

- DIMA TE0211 Biais de corrélation illusoire (INFORM, confiance 0.90) : « Évidemment que c'est lié, il suffit de regarder les chiffres. » (indices : Évidemment que c'est lié, il suffit de regarder les chiffres, Après #MeToo, le nombre de divorces a augmenté. Évidemment que c'est lié)

### 5

Les hommes alpha obtiennent toujours ce qu'ils veulent. Si tu es seul, c'est que tu es un bêta et c'est ta faute. Réveille-toi, prends la pilule rouge.

- DIMA TE0321 Stéréotype implicite (MEMORISE, confiance 0.90) : « Les hommes alpha obtiennent toujours ce qu'ils veulent. » (indices : hommes alpha, bêta)
- hors DIMA HIER_ALPHA_BETA Hiérarchie alpha/bêta (confiance 0.90) : « Les hommes alpha obtiennent toujours ce qu'ils veulent. » (indices : alpha, bêta, hommes alpha)
- hors DIMA AWAKENING_CUE Injonction d'éveil (confiance 0.90) : « Réveille-toi, prends la pilule rouge. » (indices : pilule rouge, Réveille-toi)
- hors DIMA SHAME_FAULT Honte et faute individuelle (confiance 0.90) : « Si tu es seul, c'est que tu es un bêta et c'est ta faute. » (indices : c'est ta faute, Si tu es seul)
- hors DIMA LONELINESS_LEVER Solitude comme levier (confiance 0.70) : « Si tu es seul, c'est que tu es un bêta et c'est ta faute. » (indices : Si tu es seul)
- hors DIMA OVERGENERALISATION Généralisation absolue (confiance 0.75) : « Les hommes alpha obtiennent toujours ce qu'ils veulent. » (indices : hommes alpha obtiennent toujours)

### 6

La société déteste les hommes. Les tribunaux donnent toujours raison aux femmes. On est la dernière minorité qu'on peut insulter.

- DIMA TE0231 Biais d'homogénéité (INFORM, confiance 0.82) : « Les tribunaux donnent toujours raison aux femmes. » (indices : toujours raison aux femmes)
- DIMA TE0132 Biais de négativité (DETECT, confiance 0.76) : « La société déteste les hommes. » (indices : La société déteste)
- hors DIMA VICTIM_MEN Récit de victime masculine (confiance 0.90) : « La société déteste les hommes. » (indices : La société déteste les hommes, dernière minorité)
- hors DIMA WOMEN_BLAME Blâme du groupe « femmes » (confiance 0.72) : « Les tribunaux donnent toujours raison aux femmes. » (indices : raison aux femmes)
- hors DIMA OVERGENERALISATION Généralisation absolue (confiance 0.90) : « La société déteste les hommes. Les tribunaux donnent toujours raison aux femmes. » (indices : toujours raison aux femmes, hommes. Les tribunaux donnent toujours)

### 7

Quelqu'un connaît une bonne recette de ratatouille ?

Aucune technique retenue.

### 8

J'ai du mal à rencontrer des gens depuis mon déménagement, vous auriez des conseils ?

Aucune technique retenue.

### 9

Cet article explique comment certains forums utilisent la peur de la solitude pour recruter des jeunes hommes.

Message écarté : il commente le phénomène (« Cet article ») au lieu de l'employer. Heuristique, à vérifier.
