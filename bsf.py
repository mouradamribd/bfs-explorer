"""Interface Streamlit de démonstration du parcours en largeur (BFS).

Lancement :
    streamlit run app.py

L'utilisateur charge son propre fichier CSV / Excel (liste d'arêtes) ou choisit
un exemple fourni, puis règle le départ, la cible et explore le parcours niveau
par niveau.
"""

from __future__ import annotations

import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import streamlit as st

from bfs import bfs
from graph_io import (
    charge_excel,
    charge_texte,
    construit_aretes,
    detecte_separateur,
    devine_colonnes,
    entete_probable,
)

DOSSIER = Path(__file__).resolve().parent

st.set_page_config(page_title="BFS — parcours en largeur", page_icon="🔍", layout="wide")

SEPARATEURS = [",", ";", "\t", "|"]
NOMS_SEPARATEURS = {
    ",": "virgule (,)",
    ";": "point-virgule (;)",
    "\t": "tabulation",
    "|": "barre verticale (|)",
}
EXEMPLES = {
    "Réseau d'amis (sans poids)": "exemple_reseau_amis.csv",
    "Villes (avec distances)": "exemple_villes_pondere.csv",
    "Petit graphe sans en-tête": "exemple_petit_graphe.csv",
}
DISPOSITIONS = ["Ressort", "Circulaire", "Kamada-Kawai", "Coquilles"]

DOCUMENTATION = """
### Le principe

Le parcours en largeur explore le graphe **par vagues successives**. On place le sommet de
départ dans une file, puis on retire un sommet, on découvre tous ses voisins encore inconnus
et on les ajoute à la fin de la file :

```python
file = deque([source])
while file:
    u = file.popleft()
    for v in voisins(u):
        if v pas encore découvert:
            distance[v] = distance[u] + 1
            file.append(v)
```

Comme la file est FIFO, le parcours termine tout le niveau *k* avant d'attaquer le niveau
*k+1* : chaque sommet est donc atteint par le plus court chemin possible (en nombre d'arêtes).

### Complexité

Chaque sommet est empilé une seule fois et chaque arête est examinée au plus deux fois :
**O(V + E)** en temps, **O(V)** en mémoire.

### Meilleur cas / pire cas

La complexité asymptotique ne change pas, mais le travail réel varie beaucoup :

- **meilleur cas** : la cible est le sommet de départ ou l'un de ses voisins, et l'arrêt
  anticipé coupe le parcours presque immédiatement ;
- **cas moyen** : la cible se trouve à mi-distance, on explore la moitié des niveaux ;
- **pire cas** : la cible est absente ou au dernier niveau, le parcours explore tout le
  graphe (et le graphe peut en plus être dense, ce qui fait exploser le nombre d'arêtes).

### Formats de fichier acceptés

| Fichier | Contenu attendu |
|---|---|
| CSV / TXT / TSV | deux colonnes : départ, arrivée (séparateur `,` `;` tabulation ou `\\|`) |
| CSV avec poids | trois colonnes : départ, arrivée, poids (le poids est ignoré par le BFS) |
| Excel (.xlsx) | mêmes colonnes, la première ligne servant d'en-tête |

Exemple minimal :

```
source,target
A,B
A,C
B,D
```

### Remarque importante sur les poids

Le BFS minimise le **nombre d'arêtes**, pas la somme des poids. Sur un graphe pondéré, c'est
Dijkstra (poids positifs) ou Bellman-Ford (poids négatifs) qu'il faut utiliser — c'est un bon
point à mentionner dans le rapport.
"""


# --------------------------------------------------------------------------- #
# Outils
# --------------------------------------------------------------------------- #

def chronometre(fonction, repetitions: int):
    """Échauffement puis médiane et écart-type sur plusieurs répétitions."""
    fonction()
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        fonction()
        temps.append((time.perf_counter() - debut) * 1000.0)
    return float(np.median(temps)), float(np.std(temps))


@st.cache_data(show_spinner=False)
def calcule_positions(aretes_tuple, oriente: bool, disposition: str, graine: int):
    graphe = nx.DiGraph() if oriente else nx.Graph()
    graphe.add_edges_from(aretes_tuple)
    if disposition == "Circulaire":
        return nx.circular_layout(graphe)
    if disposition == "Kamada-Kawai":
        return nx.kamada_kawai_layout(graphe)
    if disposition == "Coquilles":
        return nx.shell_layout(graphe)
    return nx.spring_layout(graphe, seed=graine)


@st.cache_data(show_spinner=False)
def serie_mesures(tailles, densite: float, repetitions: int, graine: int):
    lignes = []
    for n in tailles:
        graphe = nx.gnp_random_graph(n, densite, seed=graine)
        aretes = list(graphe.edges())
        mediane_bfs, ecart_bfs = chronometre(lambda a=aretes: bfs(a, 0), repetitions)
        mediane_nx, ecart_nx = chronometre(
            lambda g=graphe: nx.single_source_shortest_path_length(g, 0), repetitions
        )
        reference = dict(nx.single_source_shortest_path_length(graphe, 0))
        calcule = dict(bfs(aretes, 0)["distance"])
        lignes.append(
            {
                "sommets": n,
                "aretes": len(aretes),
                "bfs_median_ms": round(mediane_bfs, 4),
                "bfs_ecart_ms": round(ecart_bfs, 4),
                "networkx_median_ms": round(mediane_nx, 4),
                "networkx_ecart_ms": round(ecart_nx, 4),
                "identique": calcule == reference,
            }
        )
    return pd.DataFrame(lignes)


def dessine_parcours(graphe, positions, resultat, etape: int, source, cible):
    """Dessine le graphe coloré jusqu'au niveau `etape`."""
    figure, axe = plt.subplots(figsize=(10, 6.8))
    distance = resultat["distance"]
    niveaux = resultat["niveaux"]
    max_niveau = max(niveaux) if niveaux else 0
    taille_noeud = 520 if graphe.number_of_nodes() <= 200 else 220

    nx.draw_networkx_edges(
        graphe, positions, ax=axe, edge_color="#d6d6d6", width=1.1,
        arrows=graphe.is_directed(), arrowsize=8, node_size=taille_noeud,
    )

    atteints = {n: d for n, d in distance.items() if d <= etape}
    restants = [n for n in graphe.nodes if n not in atteints]
    if restants:
        nx.draw_networkx_nodes(
            graphe, positions, nodelist=restants, node_color="#eeeeee",
            edgecolors="#c8c8c8", linewidths=0.8, node_size=taille_noeud, ax=axe,
        )

    if atteints:
        cmap = plt.get_cmap("viridis")
        liste, couleurs = [], []
        for sommet, niveau in sorted(atteints.items(), key=lambda x: (x[1], str(x[0]))):
            liste.append(sommet)
            ratio = niveau / max_niveau if max_niveau else 0.0
            couleurs.append(cmap(0.15 + 0.65 * ratio))
        nx.draw_networkx_nodes(
            graphe, positions, nodelist=liste, node_color=couleurs,
            edgecolors="#2f2f2f", linewidths=0.9, node_size=taille_noeud, ax=axe,
        )
        frontiere = [n for n, d in atteints.items() if d == etape]
        if frontiere:
            nx.draw_networkx_nodes(
                graphe, positions, nodelist=frontiere, node_color="none",
                edgecolors="#e67e22", linewidths=2.6,
                node_size=taille_noeud + 90, ax=axe,
            )

    chemin = resultat.get("chemin")
    if chemin and len(chemin) > 1 and distance.get(chemin[-1], 10 ** 9) <= etape:
        nx.draw_networkx_edges(
            graphe, positions, edgelist=list(zip(chemin[:-1], chemin[1:])),
            edge_color="#e63946", width=3.0, arrows=graphe.is_directed(),
            arrowsize=12, node_size=taille_noeud, ax=axe,
        )

    nx.draw_networkx_nodes(
        graphe, positions, nodelist=[source], node_color="#2e86de", node_shape="s",
        node_size=taille_noeud + 80, edgecolors="#123a63", linewidths=1.6, ax=axe,
    )
    if cible is not None:
        nx.draw_networkx_nodes(
            graphe, positions, nodelist=[cible], node_color="#f1c40f", node_shape="*",
            node_size=taille_noeud + 260, edgecolors="#7d6608", linewidths=1.2, ax=axe,
        )

    if graphe.number_of_nodes() <= 120:
        nx.draw_networkx_labels(graphe, positions, font_size=7.5, ax=axe)

    axe.set_title(f"Niveau affiché : {etape} / {max_niveau}", fontsize=12)
    axe.axis("off")
    figure.tight_layout()
    return figure


def trace_mesures(dfm: pd.DataFrame):
    figure, axe = plt.subplots(figsize=(7.6, 4.8))
    axe.loglog(dfm["sommets"], dfm["bfs_median_ms"], "o-", label="BFS pur Python")
    axe.loglog(dfm["sommets"], dfm["networkx_median_ms"], "s-", label="networkx (référence)")
    axe.set_xlabel("Nombre de sommets n")
    axe.set_ylabel("Temps médian (ms)")
    axe.set_title("BFS : temps d'exécution selon la taille (échelle log-log)")
    axe.grid(True, which="both", linestyle=":", alpha=0.5)
    axe.legend()
    figure.tight_layout()
    return figure


# --------------------------------------------------------------------------- #
# Barre latérale : chargement des données
# --------------------------------------------------------------------------- #

st.title("Parcours en largeur — interface de démonstration")

st.sidebar.header("Graphe")
fichier = st.sidebar.file_uploader(
    "Fichier CSV ou Excel", type=["csv", "txt", "tsv", "xlsx", "xls"]
)
exemple = st.sidebar.selectbox("… ou un exemple fourni", ["(aucun)"] + list(EXEMPLES))

texte = None
contenu_excel = None

if fichier is not None:
    brut = fichier.getvalue()
    if fichier.name.lower().endswith((".xlsx", ".xls")):
        contenu_excel = brut
    else:
        for encodage in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                texte = brut.decode(encodage)
                break
            except UnicodeDecodeError:
                continue
elif exemple != "(aucun)":
    texte = (DOSSIER / EXEMPLES[exemple]).read_text(encoding="utf-8-sig")

if texte is None and contenu_excel is None:
    st.info(
        "Charge ton fichier CSV/Excel à gauche, ou choisis un exemple fourni. "
        "Le fichier doit contenir au moins deux colonnes : départ et arrivée."
    )
    st.markdown(DOCUMENTATION)
    st.stop()

# Lecture des données ------------------------------------------------------- #

df = None
if contenu_excel is not None:
    try:
        df = charge_excel(contenu_excel)
    except Exception as exc:
        st.error(f"Lecture du classeur impossible : {exc}")
        st.stop()
else:
    separateur_auto = detecte_separateur(texte)
    separateur = st.sidebar.selectbox(
        "Séparateur",
        SEPARATEURS,
        index=SEPARATEURS.index(separateur_auto) if separateur_auto in SEPARATEURS else 0,
        format_func=lambda s: NOMS_SEPARATEURS[s],
    )
    entete = st.sidebar.checkbox(
        "Première ligne = en-tête", value=entete_probable(texte, separateur)
    )
    try:
        df = charge_texte(texte, separateur, entete)
    except Exception as exc:
        st.error(f"Lecture du fichier impossible : {exc}")
        st.stop()

if df is None or df.shape[1] < 2:
    st.error("Le fichier doit contenir au moins deux colonnes : départ et arrivée.")
    st.stop()

colonnes = list(df.columns)
defaut = devine_colonnes(df)
index_u = colonnes.index(defaut[0]) if defaut and defaut[0] in colonnes else 0
index_v = (
    colonnes.index(defaut[1]) if defaut and defaut[1] in colonnes and len(colonnes) > 1
    else min(1, len(colonnes) - 1)
)

with st.sidebar.expander("Colonnes", expanded=True):
    colonne_u = st.selectbox("Colonne de départ", colonnes, index=index_u)
    colonne_v = st.selectbox("Colonne d'arrivée", colonnes, index=index_v)

if colonne_u == colonne_v:
    st.error("Les colonnes de départ et d'arrivée doivent être différentes.")
    st.stop()

if defaut and defaut[2]:
    st.sidebar.caption(
        f"Colonne « {defaut[2]} » détectée comme poids. Le BFS ignore les poids : "
        "il minimise le nombre d'arêtes, pas la somme des poids."
    )

aretes = construit_aretes(df, colonne_u, colonne_v)
if not aretes:
    st.error("Aucune arête valide : vérifie les colonnes sélectionnées.")
    st.stop()

st.sidebar.caption(f"{len(df)} lignes lues, {df.shape[1]} colonnes, {len(aretes)} arêtes.")
oriente = st.sidebar.checkbox("Graphe orienté", value=False)

graphe = nx.DiGraph() if oriente else nx.Graph()
graphe.add_edges_from(aretes)
noeuds = sorted(graphe.nodes(), key=str)

# Sommet par défaut : celui qui a le plus de voisins (parcours plus intéressant)
degres = dict(graphe.degree())
depart_defaut = max(noeuds, key=lambda n: (degres.get(n, 0), str(n)))

source = st.sidebar.selectbox("Sommet de départ", noeuds, index=noeuds.index(depart_defaut))
cible_choisie = st.sidebar.selectbox("Sommet cible (facultatif)", ["(aucun)"] + noeuds, index=0)
disposition = st.sidebar.selectbox("Disposition", DISPOSITIONS)
graine = st.sidebar.number_input("Graine de la disposition", min_value=0, max_value=9999, value=42, step=1)

cible = None if cible_choisie == "(aucun)" else cible_choisie

# --------------------------------------------------------------------------- #
# Calcul du parcours
# --------------------------------------------------------------------------- #

debut = time.perf_counter()
try:
    resultat = bfs(aretes, source, cible, oriente=oriente)
except ValueError as exc:
    st.error(str(exc))
    st.stop()
duree_ms = (time.perf_counter() - debut) * 1000.0

max_niveau = max(resultat["niveaux"]) if resultat["niveaux"] else 0

onglet_parcours, onglet_mesures, onglet_code, onglet_doc = st.tabs(
    ["Parcours", "Mesures", "Code source", "Documentation"]
)

# --------------------------------------------------------------------------- #
# Onglet 1 : visualisation du parcours
# --------------------------------------------------------------------------- #

with onglet_parcours:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Sommets atteints", f"{len(resultat['distance'])} / {graphe.number_of_nodes()}")
    m2.metric("Niveaux explorés", max_niveau)
    if cible is not None:
        distance_cible = resultat["distance"].get(cible)
        m3.metric(
            "Distance à la cible",
            "∞ (inatteignable)" if distance_cible is None else distance_cible,
        )
    else:
        m3.metric("Distance à la cible", "—")
    m4.metric("Temps du BFS", f"{duree_ms:.3f} ms")

    if cible is not None:
        if resultat["chemin"]:
            st.success("Plus court chemin : " + " → ".join(map(str, resultat["chemin"])))
        else:
            st.warning("Aucun chemin entre le sommet de départ et la cible.")

    if graphe.number_of_nodes() > 1500:
        st.info(
            "Graphe volumineux : l'affichage graphique est désactivé pour rester fluide. "
            "Les statistiques et l'onglet Mesures restent disponibles."
        )
    else:
        etape = st.slider("Niveau affiché", 0, max_niveau, max_niveau)
        positions = calcule_positions(tuple(aretes), oriente, disposition, int(graine))
        figure = dessine_parcours(graphe, positions, resultat, etape, source, cible)
        st.pyplot(figure)
        plt.close(figure)
        st.caption(
            "Bleu = sommet de départ, étoile = cible, anneau orange = frontière du niveau "
            "affiché, arêtes rouges = plus court chemin."
        )

    if len(resultat["distance"]) <= 300:
        with st.expander("Tableau des distances"):
            lignes = []
            for sommet, niveau in sorted(
                resultat["distance"].items(), key=lambda x: (x[1], str(x[0]))
            ):
                parent = resultat["parent"].get(sommet)
                lignes.append(
                    {
                        "Sommet": sommet,
                        "Distance": niveau,
                        "Prédécesseur": parent if parent is not None else "—",
                    }
                )
            st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True)

# --------------------------------------------------------------------------- #
# Onglet 2 : mesures de temps
# --------------------------------------------------------------------------- #

with onglet_mesures:
    st.subheader("Statistiques de temps")
    st.write(
        "Graphes aléatoires de même densité, graine fixe, échauffement puis médiane sur "
        "plusieurs répétitions. Les distances calculées sont comparées à networkx."
    )
    tailles_texte = st.text_input(
        "Tailles (nombre de sommets, séparés par des virgules)",
        "200, 500, 1000, 2000, 5000",
    )
    densite = st.slider("Probabilité d'arête", 0.001, 0.05, 0.01, 0.001, format="%.3f")
    repetitions = st.slider("Répétitions par taille", 3, 25, 5)

    if st.button("Lancer les mesures", type="primary"):
        try:
            tailles = tuple(
                sorted({int(t) for t in tailles_texte.replace(" ", "").split(",") if t})
            )
        except ValueError:
            tailles = ()
            st.error("Tailles invalides : utilise des nombres séparés par des virgules.")
        if tailles:
            with st.spinner("Mesures en cours…"):
                st.session_state["mesures"] = serie_mesures(tailles, densite, repetitions, 42)

    if "mesures" in st.session_state:
        dfm = st.session_state["mesures"]
        tableau = dfm.rename(
            columns={
                "sommets": "Sommets",
                "aretes": "Arêtes",
                "bfs_median_ms": "BFS médian (ms)",
                "bfs_ecart_ms": "Écart-type (ms)",
                "networkx_median_ms": "networkx (ms)",
                "networkx_ecart_ms": "Écart-type nx (ms)",
                "identique": "Identique à networkx",
            }
        )
        st.dataframe(tableau, hide_index=True, use_container_width=True)
        figure_mesures = trace_mesures(dfm)
        st.pyplot(figure_mesures)
        plt.close(figure_mesures)
        if bool(dfm["identique"].all()):
            st.success("Validation : les distances calculées sont identiques à celles de networkx.")
        else:
            st.error("Attention : les distances diffèrent de la référence networkx.")
        st.caption(
            "Pour la comparaison avec un moteur compilé (scipy), lance `python benchmark.py`."
        )

# --------------------------------------------------------------------------- #
# Onglet 3 : code source
# --------------------------------------------------------------------------- #

with onglet_code:
    st.subheader("Implémentation Python")
    st.write("Contenu de `bfs.py` :")
    try:
        st.code((DOSSIER / "bfs.py").read_text(encoding="utf-8"), language="python")
    except OSError as exc:
        st.warning(f"Impossible de lire bfs.py : {exc}")

# --------------------------------------------------------------------------- #
# Onglet 4 : documentation
# --------------------------------------------------------------------------- #

with onglet_doc:
    st.markdown(DOCUMENTATION)