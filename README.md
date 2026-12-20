# 🔍 BFS Explorer

Interface d'analyse de graphes autour du **parcours en largeur (BFS)** : import de
fichiers, visualisation niveau par niveau, chemin le plus court et mesures de
performance reproductibles.

Projet réalisé en Python avec Streamlit, networkx et matplotlib.

## ✨ Fonctionnalités

- **Import** de fichiers CSV / TXT / TSV / Excel (liste d'arêtes), avec détection
  automatique du séparateur et de l'en-tête
- **Validation** des données : nœuds, arêtes, doublons, boucles, composantes déconnectées
- **Visualisation du parcours** : animation vague par vague, plus court chemin mis en
  évidence, front de vague, nœuds non atteints
- **Mesures** : votre graphe (BFS vs networkx, meilleur cas / pire cas / parcours complet)
  et comparaison sur graphes aléatoires de tailles croissantes (courbes log-log)
- **Thème clair / sombre** commutable dans l'interface
- **Documentation intégrée** : principe, complexité, formats acceptés

## 🚀 Installation

Prérequis : Python 3.10 ou plus récent.

```bash
# 1. Cloner le dépôt
git clone https://github.com/mouradamribd/bfs-explorer.git
cd bfs-explorer

# 2. Installer les dépendances
pip install -r requirements.txt
```

Sous Windows, `py -m pip install -r requirements.txt` fonctionne aussi.

## ▶️ Lancer l'interface

```bash
streamlit run app.py
```

Le navigateur s'ouvre sur `http://localhost:8501`.

## 📁 Structure du projet

| Fichier | Rôle |
|---|---|
| `bfs.py` | implémentation du BFS (bibliothèque standard uniquement) |
| `graph_io.py` | lecture des CSV / Excel (séparateur, en-tête, colonnes) |
| `app.py` | interface Streamlit (5 pages) |
| `benchmark.py` | mesures reproductibles pour le rapport (`resultats/`) |
| `exemple_*.csv` | jeux de données d'exemple |
| `.streamlit/config.toml` | thème de l'interface |
| `requirements.txt` | dépendances Python |

## 📄 Format des données

Chaque ligne décrit une arête : deux colonnes minimum (départ, arrivée).

```csv
source,target
A,B
A,C
B,D
```

Une troisième colonne numérique est lue comme un **poids** : elle est affichée mais
ignorée par le BFS (qui minimise le nombre d'arêtes, pas la somme des poids).

## 📊 Mesures en ligne de commande

```bash
python -m benchmark
```

Génère dans `resultats/` : `mesures.csv`, `cas.csv` et les courbes PNG, prêtes à
insérer dans un rapport.

## 🧪 Vérification rapide

```bash
python bfs.py
```

Affiche les distances depuis `A` et le chemin `A → B → D → E` sur le petit graphe
interne au module.