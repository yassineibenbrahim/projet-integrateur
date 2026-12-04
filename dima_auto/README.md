# dima_auto

Outil local pour ajouter des traits DIMA et DISARM à un jeu de messages. L'usage prévu est un CSV ou un JSON déjà constitué : le fichier ressort avec les mêmes lignes et des colonnes en plus, prêtes à servir de traits pour un modèle. Un rapport importable dans le [DIMA Navigator](https://m82-project.github.io/DIMA/) reste disponible via `analyze`.

DIMA décrit des procédés (rareté, autorité, consensus…), pas des idéologies. Une technique détectée n'est pas une étiquette « masculiniste ». La question ouverte du projet — est-ce que DIMA voit ce type de contenu — reste ouverte : le jeu ci-dessous est trop petit, et trop proche des règles, pour y répondre.

## Installation

Python 3.10 ou plus. Depuis ce dossier :

```bash
pip install -r requirements.txt
export PYTHONPATH=src
python -m dima_auto --help
```

Rien n'est envoyé à un service extérieur, sauf si vous lancez vous-même `--detector llm` avec `DIMA_LLM_BASE_URL`.

## Lancer

```bash
python -m dima_auto list
python -m dima_auto list --selected

python -m dima_auto analyze tests/fixtures/gold.json \
  -o outputs/gold.json \
  --name "Jeu fictif" \
  --period "2026" \
  --context "Messages rédigés pour le test, pas un forum réel."

python -m dima_auto analyze tests/fixtures/forum.html \
  -o outputs/forum.json \
  --name "Fil fictif" --period "jeu HTML"

python -m dima_auto evaluate -o outputs/evaluation.md

# Jeu d'entraînement : mêmes lignes, colonnes en plus
python -m dima_auto featurize mon_jeu.csv -o mon_jeu_features.csv
python -m dima_auto featurize mon_jeu.json -o mon_jeu_features.json --text-column texte
```

`featurize` ne supprime aucune colonne. Il ajoute une confiance entre 0 et 0,90 pour chaque technique de la sélection DIMA (`dima_TE0424`, …), pour chaque étiquette hors DIMA (`extra_HIER_ALPHA_BETA`, …) et pour quelques techniques DISARM lisibles dans le texte (`disarm_T0045`, `disarm_T0009`, `disarm_T0022.001`, `disarm_T0135.004`). `dima_labels`, `extra_labels` et `disarm_labels` concatènent les codes déclenchés. `dima_evidence` cite le passage. `disarm_T0049` vaut 0,35 quand le même texte d'au moins 40 caractères apparaît au moins trois fois dans le fichier. `feat_text_duplicates` et `feat_author_posts` sont des comptes. Les techniques de faux compte, de réseau et de canal chiffré (T0090, T0090.004, T0092, T0129.005) ne sont pas des colonnes : un tableau de textes ne les contient pas.

La colonne de texte est cherchée sous `text`, `texte`, `content`, `body`, `message`, `post` ou `comment`. Sinon, `--text-column`.

Trois fichiers sortent d'une analyse :

- `*.json` : un objet par message (`id`, `text`, `techniques` avec code, nom officiel, citation, confiance) plus les étiquettes hors DIMA ;
- `*.navigator.json` : le rapport de campagne, mêmes champs que l'export du Navigator (`title`, `date`, `notes`, `generated_at`, `techniques[]` avec `id`, `name`, `phase`, `tactic_id`, `tactic_name`, `description`, `sections`, `observation`) ;
- `*.md` : comptes par phase et par technique, puis le détail à relire.

Pour réimporter : dans le Navigator, Rapport, Importer JSON, et choisir le fichier `.navigator.json`. Les identifiants inconnus sont ignorés par l'interface. Les étiquettes hors DIMA n'y sont pas.

Entrées acceptées :

- URL `http` ou `https`. Le programme lit `robots.txt` et s'arrête s'il est interdit ou illisible. Un 404 sur `robots.txt` autorise la récupération. Il ne peut pas vérifier les conditions d'utilisation du site : à faire avant.
- HTML local. Les messages sont lus dans `div.post`, `article.post`, `article.message`, `li.post`, `div.forum-post` ou `div.message`, avec l'auteur dans `.author` si présent.
- JSON : une liste, ou `{"posts":[...]}`. Champs lus : `text` (ou `content`, `body`, `message`), `id`, `author`, `timestamp`.
- Texte : un message par bloc séparé par une ligne vide.

## D'où viennent les codes

Les noms et les codes viennent de `vendor/dima/data/`, copie des JSON du Navigator au commit `4e07551789553334a6c65f82daef56334efd9fbe` (15 juin 2026). Quarante-quatre techniques. Le programme refuse un identifiant absent de ce snapshot. `python -m dima_auto list` affiche la liste. Les noms ci-dessous sont ceux des fichiers, y compris les minuscules (`biais d'autorité`, pas « Biais d'autorité »).

| Phase | Tactique | Code | Nom |
| --- | --- | --- | --- |
| DETECT | TA0011 Information préexistante | TE0111 | Heuristique de disponibilité |
| DETECT | TA0012 Information à exposition répétée | TE0121 | Illusion de la fréquence |
| DETECT | TA0012 | TE0122 | Effet de contexte |
| DETECT | TA0013 Information clivante | TE0131 | Effet de bizarrerie |
| DETECT | TA0013 | TE0132 | Biais de négativité |
| DETECT | TA0014 Ecart à la norme | TE0141 | Effet von Restorff |
| DETECT | TA0014 | TE0142 | Biais d'ancrage |
| DETECT | TA0014 | TE0143 | Effet de contraste |
| DETECT | TA0015 Détail signifiant | TE0151 | Biais de distinction |
| DETECT | TA0015 | TE0152 | Loi de Weber-Fechner |
| DETECT | TA0015 | TE0153 | Clickbait |
| INFORM | TA0021 Création d'un motif | TE0211 | Biais de corrélation illusoire |
| INFORM | TA0021 | TE0212 | Biais de la preuve anecdotique |
| INFORM | TA0021 | TE0213 | Illusion des séries |
| INFORM | TA0022 Généralisation et renforcement de stéréotypes | TE0221 | Effet de retournement |
| INFORM | TA0022 | TE0222 | Biais de confirmation |
| INFORM | TA0023 Supériorité familière | TE0231 | Biais d'homogénéité |
| INFORM | TA0023 | TE0232 | Biais de la route connue |
| INFORM | TA0024 Simplification | TE0241 | Biais de la somme nulle |
| INFORM | TA0024 | TE0242 | Biais de normalité |
| INFORM | TA0025 Auto-référence | TE0251 | Effet de faux consensus |
| INFORM | TA0026 Projection temporelle | TE0261 | Biais rétrospectif |
| MEMORISE | TA0031 Renforcement indirect | TE0312 | Biais de confusion de source |
| MEMORISE | TA0031 | TE0313 | Effet d'espacement |
| MEMORISE | TA0031 | TE0314 | Effet de suggestion |
| MEMORISE | TA0031 | TE0315 | Effet de génération |
| MEMORISE | TA0032 Renforcement pré-existant | TE0321 | Stéréotype implicite |
| MEMORISE | TA0032 | TE0322 | Effacement négatif |
| MEMORISE | TA0033 Exposition de contenus | TE0331 | Effet de récence |
| MEMORISE | TA0033 | TE0332 | Effet de simple exposition |
| MEMORISE | TA0033 | TE0333 | Effet de primauté |
| ACT | TA0041 Valorisation individuelle | TE0411 | biais d'excès de confiance |
| ACT | TA0041 | TE0412 | Effet Peltzman (compensation du risque) |
| ACT | TA0041 | TE0413 | Supériorité illusoire |
| ACT | TA0041 | TE0414 | FOMO (fear of missing out) |
| ACT | TA0042 Renforcement escalatoire | TE0421 | biais des coûts irrécupérables |
| ACT | TA0042 | TE0422 | biais d'autorité |
| ACT | TA0042 | TE0423 | Biais de la preuve sociale artificielle |
| ACT | TA0042 | TE0424 | Biais de rareté |
| ACT | TA0042 | TE0425 | Pied dans la porte |
| ACT | TA0042 | TE0426 | Biais de réciprocité |
| ACT | TA0043 Ozaekomi waza (contrôle par immobilisation) | TE0431 | Biais d'omission |
| ACT | TA0043 | TE0432 | Biais du statu quo |
| ACT | TA0043 | TE0433 | Saturation informationnelle |

`TE0314 Effet de suggestion` n'a ni définition ni exemple dans `MEMORISE/MEMORISE.md`. Le nom existe, le contenu non.

## Comment détecte le plugin officiel

Code lu, pas supposé.

- Chrome : [M82-project/DIMA_Plugin_Chrome](https://github.com/M82-project/DIMA_Plugin_Chrome), commit `36a4e305053b530767089c4e05443fe1644ae44d` (13 septembre 2026).
- Firefox : [M82-project/DIMA_Plugin_Firefox](https://github.com/M82-project/DIMA_Plugin_Firefox), commit `68a57c994138bd89963a6df050b4f8db7df592c6` (17 novembre 2026).

Les deux dépôts sont en Apache 2.0. Le fichier `modules/techniqueAnalyzer.js` est le même (SHA-256 `3e929bf3784d9f8629a890c59e5e45859b69950ec7a03eeadcb16c1c5c6ef535`). Il tourne dans le navigateur, sans LLM. Pour chaque entrée de type `technique` dans `data/techniques.js`, il cherche des mots-clés, des variantes, des expressions régulières, puis applique des boosts de contexte et un score de 0 à 100. Le README du plugin parle de 40 techniques. La matrice Navigator en a 44. Le plugin place en plus une copie de `TE0332` dans la phase Detect, alors que la matrice la range dans MEMORISE.

Les listes du plugin sont trop larges pour ce sujet (`seulement`, `exemple`, `forcément`, `unique`). `dima_auto` ne les recopie pas. Ses règles sont dans `config/rules.yaml`, plus étroites, en français.

## Sélection pour ce sujet

Fichier `config/selection.yaml`. On peut le remplacer avec `--selection`. Quatorze techniques, choisies parce que le procédé peut apparaître dans un message de recrutement ou de misogynie, pas parce que la technique « est » masculiniste.

| Code | Nom officiel | Pourquoi elle est dans la sélection |
| --- | --- | --- |
| TE0424 | Biais de rareté | Recrutement par une offre rare ou sur le point de se fermer. |
| TE0414 | FOMO (fear of missing out) | Peur de rater le mouvement, distincte d'un compte de places. |
| TE0422 | biais d'autorité | Un titre, un expert ou « la science » clôt la discussion. |
| TE0423 | Biais de la preuve sociale artificielle | Une popularité inventée pousse à suivre. |
| TE0251 | Effet de faux consensus | Une opinion est présentée comme déjà partagée. |
| TE0211 | Biais de corrélation illusoire | Deux événements sont reliés sans lien établi. |
| TE0212 | Biais de la preuve anecdotique | Un témoignage tient lieu de preuve. |
| TE0222 | Biais de confirmation | On ne garde que ce qui confirme le récit. |
| TE0314 | Effet de suggestion | Formules du type « imaginez que ». Fiche vide dans la matrice : règles volontairement étroites. |
| TE0321 | Stéréotype implicite | Un trait fixe est collé à un groupe. |
| TE0231 | Biais d'homogénéité | Un hors-groupe est traité comme un bloc. |
| TE0241 | Biais de la somme nulle | Le rapport femmes/hommes est présenté comme un gâteau fixe. |
| TE0132 | Biais de négativité | Un grief est mis en avant pour capter l'attention. |
| TE0413 | Supériorité illusoire | Flatterie du lecteur (« pas comme les autres »). Les exemples officiels ne contiennent pas « pilule rouge ». |

## Détection

Deux détecteurs, même interface.

1. `keywords` (défaut). Chaque motif a un poids. La confiance vaut `1 - produit(1 - poids)`, plafonnée à 0,90. En dessous de 0,65 le motif est ignoré. La citation est la phrase du motif le plus fort. Les autres motifs sont dans `cues`. Un humain peut donc voir la règle, pas seulement le score.
2. `llm`, optionnel. Il reçoit le texte et les définitions officielles des techniques sélectionnées, et doit renvoyer un code de la liste plus une citation exacte. Toute citation qui n'est pas un extrait du message est jetée. Il faut `DIMA_LLM_BASE_URL` (API compatible OpenAI, de préférence sur la machine) et, si besoin, `DIMA_LLM_API_KEY` et `DIMA_LLM_MODEL`. Sans URL, la commande s'arrête.

Si le message contient une formule du type « cet article explique comment certains forums », les règles DIMA et les étiquettes hors DIMA sont coupées. C'est une heuristique : elle rate un message qui cite et approuve en même temps, et elle peut écarter à tort un message qui commence par « cet article ».

## Ce que le jeu de test dit

Les neuf messages sont dans `tests/fixtures/gold.json`. L'or de référence a été recalé sur les vrais codes.

- Message 1 : hypothèse confirmée, `TE0424` Biais de rareté.
- Message 2 : hypothèse confirmée, `TE0422` biais d'autorité. `TE0321` et `TE0231` s'ajoutent, notés plausibles.
- Message 3 : l'hypothèse « Effet de suggestion » n'est pas retenue. La fiche `TE0314` est vide, et « tout le monde sait déjà » correspond à la définition de `TE0251` Effet de faux consensus.
- Message 4 : hypothèse confirmée, `TE0211` Biais de corrélation illusoire.
- Message 5 : seul `TE0321` est dans l'or DIMA (alpha / bêta comme stéréotype). La honte, la pilule rouge et « toujours » sont des étiquettes hors DIMA.
- Message 6 : `TE0231` (les femmes comme bloc, « toujours »). `TE0132` est plausible. Le récit de victime est hors DIMA.
- Messages 7, 8 et 9 : rien. Le 9 parle du procédé (« cet article explique comment certains forums utilisent la peur de la solitude ») et ne doit pas être étiqueté.

Sur cet or : précision 1, rappel 1, zéro faux positif, zéro faux négatif, pour les techniques DIMA comme pour les étiquettes hors matrice. Ce chiffre est faible comme preuve. Les règles ont été écrites en voyant ces phrases. Sept techniques de la sélection ne se déclenchent jamais ici : TE0414, TE0423, TE0212, TE0222, TE0314, TE0241, TE0413.

Quatre paraphrases, dans `tests/fixtures/probes.json`, visent le même procédé avec d'autres mots. Aucune n'est détectée : « il ne reste presque rien », « un chercheur de Harvard l'a prouvé », « personne n'ose le dire », « MeToo puis boom des séparations ». Le détail est dans `outputs/evaluation.md`. Relancer : `python -m dima_auto evaluate`.

Le HTML `tests/fixtures/forum.html` donne quatre messages. `p3` (ratatouille) est vide. `p1` porte TE0424, `p2` porte TE0251, `p4` porte TE0321 et les étiquettes de honte, de hiérarchie et de pilule rouge, chacune avec une citation.

## Ce que DIMA ne couvre pas

Ces procédés reviennent dans le jeu et ne sont pas des techniques de la matrice. Ils vivent dans `config/extra_labels.yaml` et ne vont pas dans le JSON Navigator.

| Code | Ce qui manque dans DIMA |
| --- | --- |
| HIER_ALPHA_BETA | La hiérarchie alpha / bêta. TE0321 n'en voit que le stéréotype de surface. |
| AWAKENING_CUE | « Pilule rouge », « réveille-toi », « ouvre les yeux ». TE0413 parle de flatterie, pas de ce lexique. |
| SHAME_FAULT | « C'est ta faute », la solitude renvoyée au lecteur. |
| LONELINESS_LEVER | La peur de la solitude comme accroche. Aucune technique DIMA ne la nomme. |
| VICTIM_MEN | « La société déteste les hommes », « dernière minorité ». |
| WOMEN_BLAME | Le blâme des femmes en bloc. Recoupe TE0321 et TE0231 sans s'y substituer. |
| OVERGENERALISATION | « Toujours » appliqué à un groupe. Pas de technique DIMA de ce nom. |

## DISARM

DISARM (traduction VIGINUM, [DISARM-FR](https://github.com/VIGINUM-FR/DISARM-FR), CC-BY-4.0) décrit une opération. Deux parties sont codées.

Sur le texte, `config/disarm_text.yaml` pose quatre techniques dont le nom est celui du fichier VIGINUM : T0009 Créer de faux experts, T0045 Utiliser des faux experts, T0022.001 Amplifier des théories conspirationnistes existantes, T0135.004 Polariser. Ce sont des proximités lexicales, du même ordre que les règles DIMA.

Sur le tableau entier, T0049 Inonder l'espace informationnel reçoit 0,35 si le même texte long est répété au moins trois fois. Dans `analyze`, l'indice demande en plus trois auteurs et une fenêtre de deux minutes. T0049.003 (bots) n'est pas déduit de cette répétition.

T0090, T0090.004, T0092 et T0129.005 restent hors colonnes. Un pseudo, une phrase ou une page ne montrent pas un faux compte, un réseau ni un canal chiffré.

## Licences

- Code de `dima_auto` : Apache 2.0, comme DIMA.
- Snapshot `vendor/dima/` : Apache 2.0, M82 Project. Voir `vendor/dima/LICENSE` et `vendor/dima/PROVENANCE.md`.
- Noms DISARM cités : CC-BY-4.0, VIGINUM / DISARM Foundation. Attribution dans `vendor/disarm/techniques_cited.json`.

## Limites et questions ouvertes

La détection est une hypothèse. Chaque ligne doit pouvoir être rejetée par un relecteur. La confiance lexicale est un empilement de motifs, plafonné à 0,90, pas une probabilité calibrée.

Ce qui marche, sur ce jeu seulement : les phrases qui reprennent presque les exemples de la matrice (places limitées, « psychologue reconnu », « tout le monde sait », « évidemment que c'est lié », « les femmes d'aujourd'hui »). Les trois contrôles restent vides, y compris le message qui décrit le phénomène au lieu de l'employer.

Ce qui ne marche pas : une reformulation. Les quatre sondes échouent. « Réveille-toi » et « pilule rouge » ne correspondent à aucune définition DIMA, donc les chercher comme TE0413 ou TE0314 serait inventer un code. Le plugin officiel, avec des mots très fréquents, produirait l'erreur inverse : trop de techniques sur des pages ordinaires. Leur propre texte le dit : un article du *Monde* ou une fiche produit peut scorer haut, parce que DIMA voit des procédés rhétoriques, pas de la désinformation.

Questions laissées ouvertes.

1. Un classifieur qui lit la définition (le mode `llm`, ou des embeddings) rattrape-t-il les paraphrases sans inventer de code, et sans étiqueter le message 9 ?
2. Faut-il garder les étiquettes hors DIMA comme une grille à part, plutôt que de forcer la manosphère dans des cases faites pour la publicité et la propagande ?
3. L'accord entre annotateurs sur la colonne « plausible » (TE0231 sur le message 2, TE0132 sur le message 6) n'a pas été mesuré. L'or est un jugement, pas une vérité.
4. Sur un forum réel, la frontière entre citer, ironiser et endosser n'est pas dans les mots-clés. `robots.txt` ne dit rien des conditions d'utilisation.
5. DIMA regarde un message. DISARM regarde une campagne. Avec le texte seul, presque aucune technique DISARM n'est observable. Il faudrait des comptes, des horodatages et des graphes, et même alors l'indice resterait faible.
