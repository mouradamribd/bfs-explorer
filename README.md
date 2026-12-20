# Projet BFS — Parcours en largeur en Python

Projet complet sur le **parcours en largeur (BFS — Breadth-First Search)** :
implémentation Python, interface de démonstration Streamlit, mesures de temps
reproductibles et exemples de fichiers de graphe.

## 1. Installation

Prérequis : Python 3.10 ou plus récent.

```powershell
py -m pip install -r requirements.txt
```

## 2. Lancer l'interface

```powershell
py -m streamlit run app.py
```

Le navigateur s'ouvre sur l'interface. Dans la barre latérale de gauche :

1. **Charger ton fichier** (CSV, TXT, TSV ou Excel) **ou** choisir un des trois exemples fournis.
2. Ajuster le **séparateur** et l'**en-tête** si besoin (détectés automatiquement).
3. Choisir les **colonnes** de départ et d'arrivée.
4. Cocher **Graphe orienté** si les arêtes ont un sens.
5. Choisir le **sommet de départ** et, si tu veux, la **cible** à rechercher.
6. Dans l'onglet **Parcours**, déplacer le curseur **Niveau affiché** pour voir le BFS
   s'étendre vague par vague.

Onglets de l'interface : **Parcours** (animation par niveaux + métriques + tableau des
distances), **Mesures** (temps BFS vs networkx sur des graphes générés), **Code source**
(le contenu de `bfs.py`), **Documentation** (principe, complexité, meilleur/pire cas, formats).

## 3. Format des fichiers de données

Le fichier décrit une **liste d'arêtes** : chaque ligne est une arête.

| Cas | Exemple de fichier | Remarque |
|---|---|---|
| CSV avec en-tête | `exemple_reseau_amis.csv` | `source,target` |
| CSV avec poids | `exemple_villes_pondere.csv` | `source;target;distance` — le BFS ignore les poids |
| Sans en-tête | `exemple_petit_graphe.csv` | deux colonnes seulement |
| Excel | ton fichier `.xlsx` | première ligne = en-tête |

Règles générales :

- 2 colonnes minimum : **départ** puis **arrivée**.
- Séparateurs acceptés : `,` `;` tabulation `|` (détection automatique, modifiable dans l'interface).
- Une 3ᵉ colonne numérique est lue comme un **poids** (affiché mais ignoré par le BFS : le
  parcours en largeur minimise le nombre d'arêtes, pas la somme des poids).
- Les libellés de sommets peuvent être des lettres, des noms de villes, des numéros…
- Encodage accepté : UTF-8 (recommandé), Windows-1252, Latin-1.

## 4. Mesures pour le rapport (sans interface)

```powershell
py -m benchmark
```

Le script génère dans `resultats/` :

- `mesures.csv` — temps médian et écart-type du BFS pur Python, de networkx et de scipy
  (moteur C) pour chaque taille de graphe ;
- `cas.csv` — meilleur cas (cible voisine), pire cas (cible absente), parcours complet ;
- `courbe_mesures.png` — courbe log-log du temps selon la taille ;
- `courbe_cas.png` — comparaison meilleur cas / pire cas.

Options : `py -m benchmark --tailles 200,1000,5000 --repetitions 9 --densite 0.02`.

Un fichier `resultats/` est créé à côté du script ; tu peux insérer les CSV et les PNG
directement dans ton rapport Word.

## 5. Contenu du dossier

| Fichier | Rôle |
|---|---|
| `bfs.py` | implémentation du BFS (bibliothèque standard uniquement) |
| `graph_io.py` | lecture des CSV / Excel (séparateur, en-tête, colonnes) |
| `app.py` | interface Streamlit de démonstration |
| `benchmark.py` | script de mesures reproductibles pour le rapport |
| `exemple_*.csv` | jeux de données d'exemple |
| `requirements.txt` | dépendances Python |

## 6. Lien avec les consignes du sujet

- **Expliquer le fonctionnement avec des exemples** → onglet *Documentation* + onglet
  *Parcours* (visualisation niveau par niveau) + les trois exemples fournis.
- **Plusieurs cas (meilleur / pire) avec statistiques de temps et code source de chaque cas**
  → onglet *Mesures* et `benchmark.py` (graphes à graine fixe, échauffement, médiane,
  écart-type, courbes log-log, et code source de chaque scénario dans `benchmark.py`).
- **Implémenter l'algorithme en Python** → `bfs.py`, sans dépendance externe.

## 7. Vérification rapide

```powershell
py bfs.py
```

Doit afficher les distances depuis `A` et le chemin `A → B → D → E` sur le petit graphe
interne au module.
