"""BFS Explorer — interface Streamlit professionnelle du parcours en largeur.

Application multipage :
    Accueil       présentation et guide de démarrage
    Données       import CSV / Excel, validation, construction du graphe
    Parcours BFS  visualisation niveau par niveau, chemin, distances
    Mesures       statistiques de temps reproductibles (meilleur / pire cas)
    Aide          principe, complexité, formats et code source

Lancement :
    py -m streamlit run app.py

Prérequis :
    - requirements.txt installé
    - config.toml placé dans le sous-dossier .streamlit/ (thème sombre par défaut)
    - le bouton « Mode jour / Mode nuit » en haut à droite change toutes les couleurs
"""

from __future__ import annotations

import html
import time
from pathlib import Path
from string import Template
from types import SimpleNamespace

import matplotlib
import matplotlib.patheffects as path_effects

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import streamlit as st

# Évite les étiquettes d'axes en mode mathématique (LaTeX) : sur certaines
# installations (Python récent), le rendu mathtext de matplotlib plante.
matplotlib.rcParams["text.parse_math"] = False

from bfs import bfs, construit_adjacence
from graph_io import (
    charge_excel,
    charge_texte,
    construit_aretes,
    detecte_separateur,
    devine_colonnes,
    entete_probable,
)

DOSSIER = Path(__file__).resolve().parent

st.set_page_config(
    page_title="BFS Explorer",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------------------------- #
# Constantes
# --------------------------------------------------------------------------- #

SEPARATEURS = [",", ";", "\t", "|"]
NOMS_SEPARATEURS = {
    ",": "Virgule ( , )",
    ";": "Point-virgule ( ; )",
    "\t": "Tabulation",
    "|": "Barre verticale ( | )",
}
EXEMPLES = {
    "Réseau d'amis": "exemple_reseau_amis.csv",
    "Villes (avec distances)": "exemple_villes_pondere.csv",
    "Petit graphe (sans en-tête)": "exemple_petit_graphe.csv",
    "Graphe final (déconnecté)": "exemple_bfs_final.csv",
}
DISPOSITIONS = ["Ressort", "Circulaire", "Kamada-Kawai", "Coquilles"]

# --------------------------------------------------------------------------- #
# Thèmes (mode nuit / mode jour) — tout passe par ces variables de couleur
# --------------------------------------------------------------------------- #

PALETTES = {
    "sombre": {
        "encre": "#08172B",
        "panneau": "#0D2138",
        "panneau_haut": "#102A46",
        "ligne": "rgba(125, 211, 252, 0.16)",
        "ligne_forte": "rgba(125, 211, 252, 0.34)",
        "texte": "#E8F1FB",
        "doux": "#8CA6C4",
        "vague": "#38BDF8",
        "sur_vague": "#06263B",
        "survol": "rgba(56, 189, 248, 0.08)",
        "grille": "rgba(125, 211, 252, 0.035)",
        "pied": "#5B7696",
        "ok": "#34D399",
        "ok_bord": "rgba(52, 211, 153, 0.40)",
        "ok_fond": "rgba(52, 211, 153, 0.10)",
        "anneau": "rgba(56, 189, 248, 0.20)",
        "fig_fond": "#0D2138",
        "fig_texte": "#E8F1FB",
        "fig_doux": "#A9C1DC",
        "fig_grille": "#2A4766",
        "arete": "#35506E",
        "noeud_vide": "#17324F",
        "bord_noeud": "#08172B",
        "etiquette": "#F8FAFC",
        "accent2": "#FBBF24",
        "alerte": "#F87171",
        "vague_claire": "#E0F2FE",
        "cible_claire": "#FEF3C7",
    },
    "clair": {
        "encre": "#F3F7FC",
        "panneau": "#FFFFFF",
        "panneau_haut": "#E4EEFA",
        "ligne": "rgba(15, 48, 86, 0.14)",
        "ligne_forte": "rgba(2, 132, 199, 0.40)",
        "texte": "#0B2239",
        "doux": "#51677F",
        "vague": "#0284C7",
        "sur_vague": "#FFFFFF",
        "survol": "rgba(2, 132, 199, 0.08)",
        "grille": "rgba(2, 132, 199, 0.07)",
        "pied": "#7A8FA6",
        "ok": "#059669",
        "ok_bord": "rgba(5, 150, 105, 0.35)",
        "ok_fond": "rgba(5, 150, 105, 0.08)",
        "anneau": "rgba(2, 132, 199, 0.18)",
        "fig_fond": "#FFFFFF",
        "fig_texte": "#0B2239",
        "fig_doux": "#475569",
        "fig_grille": "#CBD5E1",
        "arete": "#94A3B8",
        "noeud_vide": "#E2E8F0",
        "bord_noeud": "#1E293B",
        "etiquette": "#0F172A",
        "accent2": "#D97706",
        "alerte": "#DC2626",
        "vague_claire": "#7DD3FC",
        "cible_claire": "#FCD34D",
    },
}

MODE = st.session_state.get("mode", "sombre")
if MODE not in PALETTES:
    MODE = "sombre"
PAL = PALETTES[MODE]

# --------------------------------------------------------------------------- #
# Feuille de style
# --------------------------------------------------------------------------- #

CSS_MODELE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

:root {
    --encre: $encre;
    --panneau: $panneau;
    --panneau_haut: $panneau_haut;
    --ligne: $ligne;
    --ligne_forte: $ligne_forte;
    --texte: $texte;
    --doux: $doux;
    --vague: $vague;
    --sur_vague: $sur_vague;
    --survol: $survol;
    --grille: $grille;
    --pied: $pied;
    --ok: $ok;
    --ok_bord: $ok_bord;
    --ok_fond: $ok_fond;
    --mono: 'IBM Plex Mono', ui-monospace, Consolas, monospace;
}

html, body, .stApp, [class*="css"] {
    font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
}

.stApp {
    background-color: var(--encre);
    background-image:
        linear-gradient(var(--grille) 1px, transparent 1px),
        linear-gradient(90deg, var(--grille) 1px, transparent 1px);
    background-size: 32px 32px;
    color: var(--texte);
}

.block-container { padding-top: 1.9rem; padding-bottom: 4rem; max-width: 1200px; }
h1, h2, h3, h4, h5, h6 { letter-spacing: -0.02em; color: var(--texte); }
[data-testid="stMarkdownContainer"] { color: var(--texte); }
[data-testid="stMarkdownContainer"] a { color: var(--vague) !important; }
[data-testid="stCaptionContainer"] { color: var(--doux) !important; }
[data-testid="stPageLink"] a,
[data-testid="stPageLink"] a *,
[data-testid="stPageLink"] span { color: var(--vague) !important; }
hr { border-color: var(--ligne) !important; }

/* --- Barre latérale --- */
section[data-testid="stSidebar"] {
    background: var(--panneau) !important;
    border-right: 1px solid var(--ligne);
}
section[data-testid="stSidebar"] a,
section[data-testid="stSidebar"] a span { color: var(--texte) !important; }
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] { background: transparent; }
section[data-testid="stSidebar"] .stButton > button { width: 100%; }

/* --- Libellés des widgets --- */
[data-testid="stWidgetLabel"] p, label p { color: var(--texte) !important; }

/* --- Boutons --- */
.stButton > button, .stDownloadButton > button {
    width: 100%;
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: border-color .15s ease, color .15s ease, filter .15s ease;
}
button[data-testid="stBaseButton-secondary"],
button[kind="secondary"],
.stButton > button:not([kind="primary"]),
.stDownloadButton > button,
.stFileUploader button {
    background: var(--panneau) !important;
    color: var(--texte) !important;
    border: 1px solid var(--ligne_forte) !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
}
button[data-testid="stBaseButton-secondary"]:hover,
button[kind="secondary"]:hover,
.stButton > button:not([kind="primary"]):hover,
.stDownloadButton > button:hover,
.stFileUploader button:hover {
    border-color: var(--vague) !important;
    color: var(--vague) !important;
}
button[data-testid="stBaseButton-primary"],
button[kind="primary"],
.stButton > button[kind="primary"] {
    background: var(--vague) !important;
    color: var(--sur_vague) !important;
    border: 1px solid transparent !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
}
button[data-testid="stBaseButton-primary"]:hover,
button[kind="primary"]:hover,
.stButton > button[kind="primary"]:hover {
    filter: brightness(1.08);
    color: var(--sur_vague) !important;
}

/* --- Bouton de thème flottant, à côté de « Deploy » --- */
div[class*="st-key-bascule_theme"] {
    position: fixed;
    top: 0.5rem;
    right: 7.4rem;
    z-index: 1000000;
    width: auto !important;
    padding: 0 !important;
    background: transparent !important;
}
div[class*="st-key-bascule_theme"] .stButton > button,
div[class*="st-key-bascule_theme"] button {
    width: 36px !important;
    height: 36px !important;
    min-height: 36px !important;
    padding: 0 !important;
    font-size: 1.08rem !important;
    line-height: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 999px !important;
    background: var(--panneau) !important;
    border: 1px solid var(--ligne_forte) !important;
    color: var(--vague) !important;
    box-shadow: 0 2px 10px rgba(2, 10, 25, 0.18);
    outline: none !important;
}
div[class*="st-key-bascule_theme"] button * { color: inherit !important; }
div[class*="st-key-bascule_theme"] .stButton > button:hover,
div[class*="st-key-bascule_theme"] button:hover {
    background: var(--survol) !important;
    border-color: var(--vague) !important;
    color: var(--vague) !important;
}
div[class*="st-key-bascule_theme"] .stButton > button:focus,
div[class*="st-key-bascule_theme"] button:focus {
    outline: none !important;
    box-shadow: 0 0 0 2px var(--survol) !important;
    border-color: var(--vague) !important;
}

/* --- Cartes de métriques --- */
.metrique {
    background: var(--panneau);
    border: 1px solid var(--ligne);
    border-radius: 16px;
    padding: 15px 18px;
    height: 100%;
}
.metrique-libelle {
    display: flex; align-items: center; gap: 8px;
    font-size: 0.72rem; font-weight: 600; letter-spacing: 0.05em;
    text-transform: uppercase; color: var(--doux);
}
.metrique-icone { color: var(--vague); display: inline-flex; }
.metrique-valeur {
    font-family: var(--mono); font-size: 1.6rem; font-weight: 600;
    color: var(--texte); margin-top: 7px; line-height: 1.15;
}
.metrique-sous { font-size: 0.78rem; color: var(--doux); margin-top: 3px; }

/* --- Titre de page --- */
.entete { padding-top: 3px; }
.entete h1 { font-size: 1.95rem; font-weight: 700; margin: 0 0 3px; }
.entete p { color: var(--doux); margin: 0; font-size: 0.95rem; }

/* --- Bandeau « plus court chemin » --- */
.bandeau {
    display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
    border: 1px solid var(--ok_bord); background: var(--ok_fond);
    border-radius: 12px; padding: 10px 15px;
}
.bandeau-etiquette {
    font-size: 0.72rem; font-weight: 700; letter-spacing: 0.05em;
    text-transform: uppercase; color: var(--ok);
}
.bandeau-texte {
    font-family: var(--mono); font-size: 0.9rem; color: var(--texte);
}

/* --- Titres de panneaux --- */
.panneau-titre { font-size: 1.02rem; font-weight: 600; color: var(--texte); }
.panneau-sous { font-size: 0.82rem; color: var(--doux); margin: 2px 0 0; }
.badge-info {
    display: inline-block; padding: 4px 12px; border-radius: 999px;
    border: 1px solid var(--ligne); background: var(--survol);
    font-family: var(--mono); font-size: 0.76rem; color: var(--doux);
    white-space: nowrap;
}
.panneau-ligne {
    display: flex; align-items: flex-start; justify-content: space-between;
    gap: 16px; flex-wrap: nowrap;
}
.panneau-ligne .badge-info { flex: none; margin-top: 2px; }
@media (max-width: 700px) { .panneau-ligne { flex-wrap: wrap; } }

/* --- Puces / légende --- */
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.chip {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 4px 12px; border-radius: 999px;
    border: 1px solid var(--ligne); background: var(--survol);
    font-size: 0.78rem; color: var(--doux); font-family: var(--mono);
}
.pastille { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }

/* --- Champs et listes déroulantes --- */
/* Force aussi le conteneur parent (certaines versions ajoutent une couche). */
[data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stTextArea"] [data-baseweb="textarea"],
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea {
    background-color: var(--panneau) !important;
    color: var(--texte) !important;
    border-color: var(--ligne) !important;
}
/* Le texte du bouton principal ne doit pas hériter d'une couleur sombre en mode clair. */
button[kind="primary"] *,
button[data-testid="stBaseButton-primary"] * { color: var(--sur_vague) !important; }
/* Messages d'information : une couche interne conserve parfois le thème natif. */
[data-testid="stAlert"] > div {
    background: transparent !important;
}

div[data-baseweb="select"] > div,
div[data-baseweb="input"],
div[data-baseweb="base-input"],
div[data-baseweb="textarea"] {
    background-color: var(--panneau) !important;
    color: var(--texte) !important;
    border-color: var(--ligne) !important;
    border-radius: 10px !important;
}
div[data-baseweb="select"] * { color: var(--texte) !important; }
div[data-baseweb="select"] svg { fill: var(--texte) !important; }
.stTextInput input, .stNumberInput input, .stTextArea textarea {
    background-color: var(--panneau) !important;
    color: var(--texte) !important;
    -webkit-text-fill-color: var(--texte) !important;
}
div[data-baseweb="popover"] ul,
div[data-baseweb="popover"] [role="listbox"] { background: var(--panneau) !important; }
div[data-baseweb="popover"] li,
div[data-baseweb="popover"] [role="option"] { color: var(--texte) !important; }
div[data-baseweb="popover"] li:hover,
div[data-baseweb="popover"] [role="option"]:hover {
    background: var(--vague) !important;
    color: var(--sur_vague) !important;
}
.stNumberInput button { background: var(--panneau) !important; color: var(--texte) !important; }
[data-testid="stCheckbox"] label,
[data-testid="stCheckbox"] label *,
[data-testid="stCheckbox"] p { color: var(--texte) !important; }

/* --- Dépôt de fichier --- */
[data-testid="stFileUploaderDropzone"] {
    background: var(--panneau) !important;
    border: 1px dashed var(--ligne_forte) !important;
    border-radius: 12px !important;
}
[data-testid="stFileUploaderDropzone"] span,
[data-testid="stFileUploaderDropzone"] small,
[data-testid="stFileUploaderDropzone"] div { color: var(--doux) !important; }
[data-testid="stFileUploaderFile"] * { color: var(--texte) !important; }

/* --- Onglets --- */
button[data-baseweb="tab"] * { color: var(--doux) !important; font-weight: 600; }
button[data-baseweb="tab"][aria-selected="true"] * { color: var(--texte) !important; }
div[data-baseweb="tab-highlight"] { background-color: var(--vague) !important; }
div[data-baseweb="tab-border"] { background-color: var(--ligne) !important; }

/* --- Conteneurs encadrés --- */
div[data-testid="stVerticalBlockBorderWrapper"] > div {
    border-color: var(--ligne) !important;
    border-radius: 16px !important;
}

/* --- Expander --- */
[data-testid="stExpander"] details {
    background: var(--panneau) !important;
    border: 1px solid var(--ligne) !important;
    border-radius: 12px !important;
}
[data-testid="stExpander"] summary p,
[data-testid="stExpander"] summary span { color: var(--texte) !important; }

/* --- Alertes (fond translucide du thème, lisible nuit et jour) --- */
[data-testid="stAlert"] {
    background: var(--survol) !important;
    border: 1px solid var(--ligne) !important;
    border-radius: 12px !important;
}
[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] div { color: var(--texte) !important; }

/* --- Curseur --- */
[data-testid="stSlider"] [data-testid="stTickBarMin"],
[data-testid="stSlider"] [data-testid="stTickBarMax"],
[data-testid="stThumbValue"] { color: var(--doux) !important; }

/* --- En-tête --- */
header[data-testid="stHeader"] { background: transparent !important; }
header[data-testid="stHeader"] * { color: var(--texte) !important; }

/* --- Bouton de repli de la barre latérale --- */
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapsedControl"] button {
    color: var(--texte) !important;
    background: transparent !important;
    border: 1px solid var(--ligne) !important;
    border-radius: 8px !important;
}
[data-testid="stSidebarCollapseButton"] button:hover,
[data-testid="stSidebarCollapsedControl"] button:hover {
    background: var(--survol) !important;
    border-color: var(--vague) !important;
    color: var(--vague) !important;
}
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stSidebarCollapsedControl"] svg { fill: currentColor !important; }

/* --- Marque (barre latérale) --- */
.marque { display: flex; align-items: center; gap: 12px; padding: 2px 2px 4px; }
.marque-icone {
    width: 40px; height: 40px; border-radius: 11px; flex: none;
    display: grid; place-items: center; color: var(--vague);
    background: var(--panneau_haut);
    border: 1px solid var(--ligne_forte);
}
.marque-titre { font-size: 1.05rem; font-weight: 700; letter-spacing: -0.01em; color: var(--texte); }
.marque-sous { font-size: 0.74rem; color: var(--doux); }

.etat {
    border-radius: 12px; padding: 12px 14px;
    border: 1px solid var(--ligne); background: var(--survol);
}
.etat-titre {
    font-size: 0.7rem; font-weight: 600; letter-spacing: 0.04em;
    color: var(--doux); text-transform: uppercase;
}
.etat-valeur { font-family: var(--mono); font-size: 0.95rem; font-weight: 600; margin-top: 3px; color: var(--texte); }
.etat-detail { font-size: 0.76rem; color: var(--doux); margin-top: 3px; word-break: break-word; }
.etat-ok { border-color: var(--ok_bord); }
.etat-ok .etat-titre { color: var(--ok); }

.etiquette-section {
    font-size: 0.68rem; font-weight: 700; letter-spacing: 0.09em;
    text-transform: uppercase; color: var(--doux);
    margin: 6px 0 2px;
}

/* --- Accueil : héros à ondes concentriques --- */
.hero {
    position: relative; overflow: hidden;
    border: 1px solid var(--ligne); border-radius: 22px;
    padding: 2.8rem 2rem 2.4rem; text-align: center;
    background: linear-gradient(180deg, var(--panneau_haut) 0%, var(--encre) 100%);
}
.hero::before {
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: repeating-radial-gradient(circle at 50% 118%,
        transparent 0 40px, $anneau 40px 41.5px);
    -webkit-mask-image: linear-gradient(180deg, transparent 12%, #000 78%);
    mask-image: linear-gradient(180deg, transparent 12%, #000 78%);
}
.hero > * { position: relative; }
.hero h1 {
    font-size: 2.7rem; font-weight: 700; letter-spacing: -0.04em;
    margin: 0 0 10px; color: var(--texte);
}
.hero-sous {
    max-width: 640px; margin: 0 auto; color: var(--doux);
    font-size: 1.04rem; line-height: 1.55;
}
.surtitre {
    display: inline-block; margin-bottom: 14px; padding: 4px 14px;
    border-radius: 999px; border: 1px solid var(--ligne_forte);
    background: var(--survol); color: var(--vague);
    font-family: var(--mono); font-size: 0.72rem; font-weight: 500; letter-spacing: 0.08em;
}

/* --- Cartes d'étapes --- */
.carte {
    background: var(--panneau); border: 1px solid var(--ligne);
    border-radius: 16px; padding: 20px 22px; height: 100%;
}
.carte-num {
    font-family: var(--mono); font-size: 0.78rem; font-weight: 600;
    color: var(--vague); letter-spacing: 0.06em; margin-bottom: 8px;
}
.carte-titre { font-weight: 600; font-size: 1.05rem; margin-bottom: 6px; color: var(--texte); }
.carte p { color: var(--doux); font-size: 0.9rem; line-height: 1.5; margin: 0; }

.etapes { color: var(--doux); font-weight: 500; font-size: 0.88rem; font-family: var(--mono); }
.pied {
    text-align: center; color: var(--pied); font-size: 0.78rem;
    padding: 2.2rem 0 0.4rem; font-family: var(--mono);
}

/* --- Tableaux HTML (remplacent le canvas Streamlit) --- */
.tableau {
    overflow: auto; max-height: 420px;
    border: 1px solid var(--ligne); border-radius: 12px;
    background: var(--panneau);
}
.tableau table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
.tableau thead th {
    position: sticky; top: 0; background: var(--panneau); color: var(--doux);
    text-align: left; font-weight: 600; padding: 10px 14px;
    border-bottom: 1px solid var(--ligne); font-size: 0.8rem; white-space: nowrap;
}
.tableau tbody td {
    padding: 8px 14px; color: var(--texte);
    border-bottom: 1px solid var(--ligne); white-space: nowrap;
}
.tableau tbody tr:last-child td { border-bottom: none; }
.tableau tbody tr:hover td { background: var(--survol); }
</style>
"""

CSS = Template(CSS_MODELE).substitute(**PAL)

# --------------------------------------------------------------------------- #
# Documentation (page Aide)
# --------------------------------------------------------------------------- #

DOC_PRINCIPE = """
Le parcours en largeur explore le graphe **par vagues successives**. On place le sommet de
départ dans une file (FIFO), puis on répète : retirer le sommet en tête de file, découvrir
tous ses voisins encore inconnus et les ajouter à la fin de la file.

**Étapes de l'algorithme**

1. Mettre le sommet de départ dans la file — distance 0.
2. Retirer le sommet en tête de file.
3. Pour chacun de ses voisins non encore découvert : noter `distance[voisin] = distance[sommet] + 1`, mémoriser son prédécesseur et l'ajouter à la file.
4. Recommencer jusqu'à ce que la file soit vide — ou jusqu'à ce que la cible soit atteinte si l'arrêt anticipé est activé.

**Le pseudocode**

```python
file = deque([source])
distance = {source: 0}

while file:
    u = file.popleft()
    for v in adjacence[u]:
        if v not in distance:
            distance[v] = distance[u] + 1
            parent[v] = u
            file.append(v)
```

Comme la file est **FIFO**, tous les sommets du niveau *k* sont traités avant ceux du niveau
*k+1* : chaque sommet est donc atteint par un chemin qui minimise le nombre d'arêtes.
"""

DOC_CAS = """
**Complexité**

| Ressource | Complexité | Explication |
|---|---|---|
| Temps | O(V + E) | chaque sommet entre une seule fois dans la file, chaque arête est examinée au plus deux fois |
| Mémoire | O(V) | file, dictionnaires de distances et de prédécesseurs |

**Meilleur cas / pire cas**

- **Meilleur cas** : la cible est le départ ou l'un de ses voisins — l'arrêt anticipé coupe le parcours presque immédiatement.
- **Cas moyen** : la cible est à mi-distance, environ la moitié des niveaux est explorée.
- **Pire cas** : la cible est absente ou au dernier niveau — tout le graphe est exploré ; un graphe dense fait en plus exploser le nombre d'arêtes.

La page **Mesures** calcule ces trois scénarios et affiche les courbes correspondantes.
"""

DOC_FORMATS = """
**Formats de fichier acceptés**

| Fichier | Contenu attendu |
|---|---|
| CSV / TXT / TSV | deux colonnes : départ, arrivée (séparateur `,` `;` tabulation ou `\\|`) |
| CSV avec poids | trois colonnes : départ, arrivée, poids (le poids est ignoré par le BFS) |
| Excel (.xlsx / .xls) | mêmes colonnes, première ligne = en-tête |

Exemple minimal :

```
source,target
A,B
A,C
B,D
```

**Remarque sur les poids**

Le BFS minimise le **nombre d'arêtes**, pas la somme des poids. Sur un graphe pondéré, il faut
utiliser Dijkstra (poids positifs) ou Bellman-Ford (poids négatifs).
"""

HARNAS_CODE = '''def chronometre(fonction, repetitions: int):
    """Échauffement, puis médiane et écart-type en millisecondes."""
    fonction()                                  # échauffement (non mesuré)
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        fonction()
        temps.append((time.perf_counter() - debut) * 1000.0)
    return float(np.median(temps)), float(np.std(temps))'''

CAS_MEILLEUR_CODE = '''# --- Meilleur cas --------------------------------------------------------- #
# Cible = voisin direct du départ (distance 1). Avec l'arrêt anticipé,
# seul le premier niveau est exploré : temps quasi constant.
adjacence = construit_adjacence(aretes, oriente)   # préparé AVANT la mesure
voisin = next(iter(G.neighbors(depart)))

temps, ecart = chronometre(
    lambda: bfs(aretes, depart, cible=voisin, oriente=oriente, adjacence=adjacence),
    repetitions=9,
)'''

CAS_PIRE_CODE = '''# --- Pire cas ------------------------------------------------------------- #
# Cible absente du graphe : l'arrêt anticipé ne se déclenche jamais,
# tout le graphe est exploré (O(V + E)).
temps, ecart = chronometre(
    lambda: bfs(aretes, depart, cible="absent", oriente=oriente, adjacence=adjacence),
    repetitions=9,
)'''

CAS_COMPLET_CODE = '''# --- Parcours complet ----------------------------------------------------- #
# Aucune cible : tout le graphe est visité, sans recherche.
temps, ecart = chronometre(
    lambda: bfs(aretes, depart, cible=None, oriente=oriente, adjacence=adjacence),
    repetitions=9,
)'''

# --------------------------------------------------------------------------- #
# Petites icônes SVG (dessinées à la main, couleur du thème)
# --------------------------------------------------------------------------- #

SVG_NOEUDS = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round"><circle cx="6" cy="6" r="2.2"/>'
    '<circle cx="18" cy="7" r="2.2"/><circle cx="12" cy="17.5" r="2.2"/>'
    '<path d="M8.2 6.4l7.6.4M7.4 8l3.2 7.3M16.8 8.9l-3.5 6.5"/></svg>'
)
SVG_NIVEAUX = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 4l8 4-8 4-8-4 8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 16l8 4 8-4"/></svg>'
)
SVG_CIBLE = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="8"/>'
    '<circle cx="12" cy="12" r="3.2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>'
)
SVG_TEMPS = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="8.4"/>'
    '<path d="M12 7.4V12l3 2"/></svg>'
)
SVG_LIGNES = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h10"/></svg>'
)
SVG_VITESSE = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round"><path d="M4 17a8 8 0 1 1 16 0"/>'
    '<path d="M12 17l4-5"/></svg>'
)
SVG_VALIDE = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="12" cy="12" r="8.4"/><path d="M8.4 12.2l2.4 2.4 4.8-5"/></svg>'
)
SVG_ARETES = (
    '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round"><circle cx="5" cy="6" r="2"/>'
    '<circle cx="19" cy="18" r="2"/><path d="M6.6 7.3l10.8 9.4"/></svg>'
)


# --------------------------------------------------------------------------- #
# Outils
# --------------------------------------------------------------------------- #


def graphe_rapide(aretes, oriente: bool):
    """Construit un graphe networkx depuis une liste d'arêtes."""
    G = nx.DiGraph() if oriente else nx.Graph()
    G.add_edges_from(aretes)
    return G


def tableau_html(donnees: pd.DataFrame) -> str:
    """Convertit un DataFrame en tableau HTML stylé (couleurs du thème actif)."""
    entetes = "".join(f"<th>{html.escape(str(c))}</th>" for c in donnees.columns)
    lignes = []
    for ligne in donnees.itertuples(index=False):
        cellules = "".join(f"<td>{html.escape(str(v))}</td>" for v in ligne)
        lignes.append(f"<tr>{cellules}</tr>")
    return (
        '<div class="tableau"><table>'
        f"<thead><tr>{entetes}</tr></thead>"
        f"<tbody>{''.join(lignes)}</tbody>"
        "</table></div>"
    )


def metrique(icone: str, libelle: str, valeur, sous_texte: str = ""):
    """Carte de métrique : libellé + icône, grande valeur, sous-texte."""
    sous = f'<div class="metrique-sous">{sous_texte}</div>' if sous_texte else ""
    st.markdown(
        f'<div class="metrique">'
        f'<div class="metrique-libelle"><span class="metrique-icone">{icone}</span>{libelle}</div>'
        f'<div class="metrique-valeur">{valeur}</div>{sous}</div>',
        unsafe_allow_html=True,
    )


def entete(titre: str, sous_titre: str):
    st.markdown(
        f'<div class="entete"><h1>{titre}</h1><p>{sous_titre}</p></div>',
        unsafe_allow_html=True,
    )


def panneau(titre: str, sous_titre: str = ""):
    sous = f'<p class="panneau-sous">{sous_titre}</p>' if sous_titre else ""
    st.markdown(f'<div class="panneau-titre">{titre}</div>{sous}', unsafe_allow_html=True)


def chronometre(fonction, repetitions: int):
    """Échauffement puis médiane et écart-type, en millisecondes."""
    fonction()
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        fonction()
        temps.append((time.perf_counter() - debut) * 1000.0)
    return float(np.median(temps)), float(np.std(temps))


@st.cache_data(show_spinner=False)
def calcule_positions(aretes_tuple, oriente: bool, disposition: str, graine: int):
    G = graphe_rapide(aretes_tuple, oriente)
    if disposition == "Circulaire":
        return nx.circular_layout(G)
    if disposition == "Kamada-Kawai":
        return nx.kamada_kawai_layout(G)
    if disposition == "Coquilles":
        return nx.shell_layout(G)
    return nx.spring_layout(G, seed=graine)


@st.cache_data(show_spinner=False)
def serie_mesures(tailles, densite: float, repetitions: int, graine: int):
    """Mesures reproductibles : BFS, networkx, meilleur cas, pire cas, parcours complet."""
    lignes = []
    for n in tailles:
        G = nx.gnp_random_graph(n, densite, seed=graine)
        aretes = list(G.edges())
        adjacence = construit_adjacence(aretes)

        bfs_ms, bfs_ec = chronometre(
            lambda a=aretes, ad=adjacence: bfs(a, 0, adjacence=ad), repetitions
        )
        nx_ms, nx_ec = chronometre(
            lambda g=G: nx.single_source_shortest_path_length(g, 0), repetitions
        )

        reference = dict(nx.single_source_shortest_path_length(G, 0))
        calcule = dict(bfs(aretes, 0, adjacence=adjacence)["distance"])

        voisins = list(G.neighbors(0))
        if voisins:
            meilleur_ms, _ = chronometre(
                lambda a=aretes, c=voisins[0], ad=adjacence: bfs(a, 0, c, adjacence=ad),
                max(3, repetitions * 2),
            )
        else:
            meilleur_ms = float("nan")

        pire_ms, _ = chronometre(
            lambda a=aretes, ad=adjacence: bfs(a, 0, "absent", adjacence=ad), repetitions
        )
        complet_ms, _ = chronometre(
            lambda a=aretes, ad=adjacence: bfs(a, 0, None, adjacence=ad), repetitions
        )

        lignes.append(
            {
                "sommets": n,
                "aretes": len(aretes),
                "bfs_median_ms": round(bfs_ms, 4),
                "bfs_ecart_ms": round(bfs_ec, 4),
                "networkx_median_ms": round(nx_ms, 4),
                "networkx_ecart_ms": round(nx_ec, 4),
                "meilleur_ms": round(meilleur_ms, 4),
                "pire_ms": round(pire_ms, 4),
                "complet_ms": round(complet_ms, 4),
                "identique": calcule == reference,
            }
        )
    return pd.DataFrame(lignes)


def mesure_graphe_charge(aretes, oriente: bool, repetitions: int = 9):
    """Mesure le BFS sur le graphe chargé par l'utilisateur, et compare à networkx."""
    G = graphe_rapide(aretes, oriente)
    adjacence = construit_adjacence(aretes, oriente)
    noeuds = sorted(G.nodes(), key=str)
    degres = dict(G.degree())
    depart = max(noeuds, key=lambda n: (degres.get(n, 0), str(n)))

    bfs_ms, bfs_ec = chronometre(
        lambda a=aretes, ad=adjacence: bfs(a, depart, oriente=oriente, adjacence=ad),
        repetitions,
    )
    nx_ms, nx_ec = chronometre(
        lambda g=G, d=depart: nx.single_source_shortest_path_length(g, d),
        repetitions,
    )

    reference = dict(nx.single_source_shortest_path_length(G, depart))
    calcule = dict(bfs(aretes, depart, oriente=oriente, adjacence=adjacence)["distance"])

    voisins = list(G.neighbors(depart))
    if voisins:
        meilleur, _ = chronometre(
            lambda a=aretes, c=voisins[0], ad=adjacence: bfs(
                a, depart, c, oriente=oriente, adjacence=ad
            ),
            max(3, repetitions * 3),
        )
    else:
        meilleur = float("nan")

    pire, _ = chronometre(
        lambda a=aretes, ad=adjacence: bfs(
            a, depart, "absent", oriente=oriente, adjacence=ad
        ),
        repetitions,
    )
    complet, _ = chronometre(
        lambda a=aretes, ad=adjacence: bfs(a, depart, None, oriente=oriente, adjacence=ad),
        repetitions,
    )

    return {
        "depart": depart,
        "bfs": bfs_ms,
        "bfs_ec": bfs_ec,
        "nx": nx_ms,
        "nx_ec": nx_ec,
        "meilleur": meilleur,
        "pire": pire,
        "complet": complet,
        "identique": calcule == reference,
    }


def _habille(axe, xlabel: str, ylabel: str):
    """Donne au graphique les couleurs du thème actif (nuit ou jour)."""
    axe.set_facecolor(PAL["fig_fond"])
    axe.set_xlabel(xlabel, color=PAL["fig_doux"])
    axe.set_ylabel(ylabel, color=PAL["fig_doux"])
    axe.tick_params(colors=PAL["fig_doux"])
    for bord in axe.spines.values():
        bord.set_color(PAL["fig_grille"])
    axe.grid(True, which="both", linestyle=":", color=PAL["fig_grille"], alpha=0.9)
    axe.legend(facecolor=PAL["fig_fond"], edgecolor=PAL["fig_grille"], labelcolor=PAL["fig_texte"])
    # Coordonnées log : formater les nombres avec une virgule française (pas de LaTeX)
    axe.xaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda valeur, _pos: _nombre_log(valeur))
    )
    axe.xaxis.set_minor_formatter(
        matplotlib.ticker.FuncFormatter(lambda valeur, _pos: "")
    )
    axe.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda valeur, _pos: _nombre_log(valeur))
    )
    axe.yaxis.set_minor_formatter(
        matplotlib.ticker.FuncFormatter(lambda valeur, _pos: "")
    )


def _nombre_log(valeur: float) -> str:
    """Nombre en texte simple : aucun passage par le moteur mathématique."""
    if not np.isfinite(valeur) or valeur <= 0:
        return ""
    if 0.000001 <= valeur < 1:
        return f"{valeur:.6f}".rstrip("0").replace(".", ",")
    if 1 <= valeur < 1000000:
        return f"{valeur:,.4f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")
    return f"{valeur:.0e}"



def trace_mesures(dfm: pd.DataFrame):
    figure, axe = plt.subplots(figsize=(7.8, 4.4))
    figure.patch.set_facecolor(PAL["fig_fond"])
    axe.loglog(dfm["sommets"], dfm["bfs_median_ms"], "o-", color=PAL["vague"], lw=2,
               label="BFS pur Python")
    axe.loglog(dfm["sommets"], dfm["networkx_median_ms"], "s-", color=PAL["accent2"], lw=2,
               label="networkx (référence)")
    _habille(axe, "Nombre de sommets n", "Temps médian (ms)")
    figure.tight_layout()
    return figure


def trace_cas(dfm: pd.DataFrame):
    figure, axe = plt.subplots(figsize=(7.8, 4.4))
    figure.patch.set_facecolor(PAL["fig_fond"])
    axe.loglog(dfm["sommets"], dfm["meilleur_ms"].clip(lower=1e-4), "o-", color=PAL["ok"],
               lw=2, label="Meilleur cas (cible voisine)")
    axe.loglog(dfm["sommets"], dfm["complet_ms"], "s-", color=PAL["vague"], lw=2,
               label="Parcours complet")
    axe.loglog(dfm["sommets"], dfm["pire_ms"], "^-", color=PAL["alerte"], lw=2,
               label="Pire cas (cible absente)")
    _habille(axe, "Nombre de sommets n", "Temps médian (ms)")
    figure.tight_layout()
    return figure


def dessine_parcours(G, positions, resultat, etape: int, source, cible):
    """Vue professionnelle du graphe : grille discrète, nœuds lumineux, étiquettes, colorbar."""
    figure, axe = plt.subplots(figsize=(10.5, 6.2))
    fond = PAL["fig_fond"]
    figure.patch.set_facecolor(fond)
    axe.set_facecolor(fond)

    distance = resultat["distance"]
    niveaux = resultat["niveaux"]
    max_niveau = max(niveaux) if niveaux else 0
    n_noeuds = G.number_of_nodes()

    if n_noeuds <= 60:
        taille = 720
    elif n_noeuds <= 300:
        taille = 320
    else:
        taille = 150

    pos = {n: (float(xy[0]), float(xy[1])) for n, xy in positions.items()}
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    largeur = max(xmax - xmin, 1e-6)
    hauteur = max(ymax - ymin, 1e-6)
    pad_x = largeur * 0.14
    pad_y = hauteur * 0.16

    # 0. Grille en pointillés (dessinée à la main, axes masqués ensuite)
    grille = PAL["fig_grille"]
    for i in range(13):
        x = xmin - pad_x + (largeur + 2 * pad_x) * i / 12
        axe.plot([x, x], [ymin - pad_y, ymax + pad_y], color=grille, lw=0.6,
                 ls=":", alpha=0.7, zorder=0)
    for j in range(9):
        y = ymin - pad_y + (hauteur + 2 * pad_y) * j / 8
        axe.plot([xmin - pad_x, xmax + pad_x], [y, y], color=grille, lw=0.6,
                 ls=":", alpha=0.7, zorder=0)

    # 1. Arêtes en fond
    nx.draw_networkx_edges(
        G, pos, ax=axe, edge_color=PAL["arete"], width=1.4, alpha=0.85,
        arrows=G.is_directed(), arrowsize=10, node_size=taille,
    )

    # 2. Nœuds non atteints (fantômes)
    atteints = {n: d for n, d in distance.items() if d <= etape}
    restants = [n for n in G.nodes if n not in atteints]
    if restants:
        axe.scatter(
            [pos[n][0] for n in restants], [pos[n][1] for n in restants],
            s=taille * 0.82, c=PAL["noeud_vide"], edgecolors=PAL["arete"],
            linewidths=1.1, alpha=0.85, zorder=2,
        )

    # 3. Halo puis nœuds atteints, colorés par niveau (même échelle que la colorbar)
    cmap = matplotlib.colormaps["viridis"]
    if atteints:
        couleurs = {}
        for sommet, niveau in atteints.items():
            ratio = niveau / max_niveau if max_niveau else 0.0
            couleurs[sommet] = cmap(ratio)
        liste = list(atteints)
        axe.scatter(
            [pos[n][0] for n in liste], [pos[n][1] for n in liste],
            s=taille * 2.3, c=[couleurs[n] for n in liste],
            edgecolors="none", alpha=0.17, zorder=1,
        )
        axe.scatter(
            [pos[n][0] for n in liste], [pos[n][1] for n in liste],
            s=taille, c=[couleurs[n] for n in liste],
            edgecolors=fond, linewidths=2.2, zorder=3,
        )
        frontiere = [n for n, d in atteints.items() if d == etape]
        if frontiere:
            axe.scatter(
                [pos[n][0] for n in frontiere], [pos[n][1] for n in frontiere],
                s=taille * 1.75, facecolors="none", edgecolors="#F59E0B",
                linewidths=2.4, zorder=4,
            )

    # 4. Plus court chemin : lueur large puis trait net
    chemin = resultat.get("chemin")
    if chemin and len(chemin) > 1 and distance.get(chemin[-1], 10**9) <= etape:
        paires = list(zip(chemin[:-1], chemin[1:]))
        nx.draw_networkx_edges(
            G, pos, edgelist=paires, edge_color="#EF4444", width=9.5, alpha=0.20,
            arrows=False, node_size=taille, ax=axe,
        )
        nx.draw_networkx_edges(
            G, pos, edgelist=paires, edge_color="#EF4444", width=3.2,
            arrows=G.is_directed(), arrowsize=14, node_size=taille, ax=axe,
        )

    # 5. Départ (carré) et cible (étoile), avec halo
    axe.scatter(
        [pos[source][0]], [pos[source][1]], s=taille * 3.2, c=PAL["vague"],
        edgecolors="none", alpha=0.16, zorder=1,
    )
    axe.scatter(
        [pos[source][0]], [pos[source][1]], s=taille * 1.45, marker="s",
        c=PAL["vague"], edgecolors=PAL["vague_claire"], linewidths=2.0, zorder=6,
    )
    if cible is not None:
        axe.scatter(
            [pos[cible][0]], [pos[cible][1]], s=taille * 2.9, marker="*",
            c=PAL["accent2"], edgecolors=PAL["cible_claire"], linewidths=1.4, zorder=7,
        )

    # 6. Étiquettes : dans le cercle si les noms sont courts, sinon dessous avec contour
    if n_noeuds <= 160:
        libelles_courts = all(len(str(n)) <= 3 for n in G.nodes)
        if libelles_courts:
            for n in G.nodes:
                x, y = pos[n]
                axe.text(
                    x, y, str(n), ha="center", va="center", fontsize=9.0,
                    fontweight="bold", color="#FFFFFF", zorder=8,
                    path_effects=[path_effects.withStroke(linewidth=2.4, foreground="#0B2239")],
                )
        else:
            taille_police = 10.0 if n_noeuds <= 40 else (8.5 if n_noeuds <= 100 else 6.5)
            decalage = np.sqrt(taille) / 2 + 7
            for n in G.nodes:
                x, y = pos[n]
                est_cible = cible is not None and n == cible
                axe.annotate(
                    str(n), (x, y),
                    xytext=(0, -(decalage + (8 if est_cible else 0))),
                    textcoords="offset points", ha="center", va="top",
                    fontsize=taille_police,
                    fontweight="bold" if n == source or est_cible else "normal",
                    color=PAL["etiquette"],
                    path_effects=[path_effects.withStroke(linewidth=3.2, foreground=fond)],
                    zorder=8,
                )

    # 7. Colorbar des niveaux 0 → max (dégradé identique aux nœuds)
    if max_niveau > 0:
        norme = matplotlib.colors.Normalize(vmin=0, vmax=max_niveau)
        sm = matplotlib.cm.ScalarMappable(norm=norme, cmap=cmap)
        barre = figure.colorbar(
            sm, ax=axe, orientation="horizontal", fraction=0.05, pad=0.05, aspect=50
        )
        if max_niveau <= 12:
            barre.set_ticks(range(0, max_niveau + 1))
        barre.ax.tick_params(colors=PAL["fig_doux"], labelsize=8)
        barre.outline.set_edgecolor(PAL["fig_grille"])
        barre.outline.set_linewidth(0.8)

    axe.set_xlim(xmin - pad_x, xmax + pad_x)
    axe.set_ylim(ymin - pad_y, ymax + pad_y)
    axe.set_axis_off()
    figure.tight_layout()
    return figure


def barre_laterale():
    """Marque + état du graphe dans la barre latérale."""
    with st.sidebar:
        st.markdown(
            '<div class="marque">'
            '<div class="marque-icone">'
            '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
            'stroke-width="1.7" stroke-linecap="round">'
            '<circle cx="6" cy="6.5" r="2.3"/><circle cx="18" cy="7.5" r="2.3"/>'
            '<circle cx="12" cy="17.5" r="2.3"/>'
            '<path d="M8.2 6.9l7.6.5M7.6 8.5l3 6.6M16.7 9.4l-3.3 6"/></svg>'
            '</div>'
            '<div><div class="marque-titre">BFS Explorer</div>'
            '<div class="marque-sous">Parcours en largeur</div></div></div>',
            unsafe_allow_html=True,
        )
        st.divider()

        aretes = st.session_state.get("aretes")
        if aretes:
            oriente = st.session_state.get("oriente", False)
            G = graphe_rapide(aretes, oriente)
            nom = html.escape(str(st.session_state.get("nom_dataset", "")))
            st.markdown(
                '<div class="etat etat-ok">'
                '<div class="etat-titre">Graphe chargé</div>'
                f'<div class="etat-valeur">{G.number_of_nodes()} nœuds · {G.number_of_edges()} arêtes</div>'
                f'<div class="etat-detail">{"orienté" if oriente else "non orienté"} · {nom}</div>'
                '</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="etat">'
                '<div class="etat-titre">Aucun graphe</div>'
                '<div class="etat-detail">Commencez par la page Données.</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        st.markdown('<div class="etiquette-section">Espace de travail</div>', unsafe_allow_html=True)


def bouton_theme():
    """Bouton icône en haut à droite : bascule mode nuit / mode jour."""
    sombre = MODE == "sombre"
    if st.button("", icon=":material/light_mode:" if sombre else ":material/dark_mode:",
                 key="bascule_theme"):
        st.session_state["mode"] = "clair" if sombre else "sombre"
        st.rerun()


def carte(numero: str, titre: str, texte: str):
    st.markdown(
        f'<div class="carte"><div class="carte-num">{numero}</div>'
        f'<div class="carte-titre">{titre}</div>'
        f'<p>{texte}</p></div>',
        unsafe_allow_html=True,
    )


def pied():
    st.markdown(
        '<div class="pied">BFS Explorer · parcours en largeur · complexité O(V + E)</div>',
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------- #
# Page : Accueil
# --------------------------------------------------------------------------- #


def page_accueil():
    st.markdown(
        '<div class="hero">'
        '<span class="surtitre">ANALYSE DE GRAPHES</span>'
        '<h1>BFS Explorer</h1>'
        '<p class="hero-sous">Importez vos données, construisez un graphe et observez le parcours en '
        'largeur <b>niveau par niveau</b> — puis mesurez ses performances réelles.</p>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.write("")

    c1, c2, c3 = st.columns(3)
    with c1:
        carte("01", "Chargez vos données",
              "Importez un fichier CSV ou Excel contenant les arêtes (départ, arrivée). "
              "La structure et les erreurs sont vérifiées automatiquement.")
    with c2:
        carte("02", "Explorez le parcours",
              "Choisissez un départ et une cible, puis déplacez le curseur de niveau "
              "pour voir le BFS se propager vague par vague.")
    with c3:
        carte("03", "Mesurez",
              "Benchmarks reproductibles : temps médian, écart-type, "
              "meilleur et pire cas, comparaison avec networkx.")

    st.write("")
    aretes = st.session_state.get("aretes")
    if aretes:
        G = graphe_rapide(aretes, st.session_state.get("oriente", False))
        st.success(
            f"Graphe prêt : **{G.number_of_nodes()} nœuds** et **{G.number_of_edges()} arêtes**. "
            "Rendez-vous sur la page **Parcours BFS**."
        )
        st.page_link(p_parcours, label="Ouvrir le parcours")
    else:
        st.info("Pour commencer, ouvrez la page **Données** et chargez un fichier ou un exemple.")
        st.page_link(p_donnees, label="Aller aux données")

    st.divider()
    st.markdown(
        """
        #### Pourquoi BFS ?

        Le parcours en largeur est l'algorithme de référence pour trouver le **plus court
        chemin en nombre d'arêtes** dans un graphe non pondéré : itinéraire sur un réseau sans
        distances, « amis à 2ᵈ degré » sur un réseau social, propagation d'une onde,
        vérification d'accessibilité… Sa complexité est **O(V + E)** : linéaire en la
        taille du graphe.
        """
    )
    pied()


# --------------------------------------------------------------------------- #
# Page : Données
# --------------------------------------------------------------------------- #


def _choisir_exemple(nom, actif):
    """Callback : active/désactive un exemple et retire le fichier importé."""
    st.session_state["exemple"] = None if actif else nom
    st.session_state.pop("fichier_sauvegarde", None)
    st.session_state["upload_generation"] = st.session_state.get("upload_generation", 0) + 1
    st.session_state.pop("mesures", None)
    st.session_state.pop("mesures_graphe", None)


def _retirer_fichier():
    """Callback : retire le fichier importé mémorisé."""
    st.session_state.pop("fichier_sauvegarde", None)
    st.session_state["upload_generation"] = st.session_state.get("upload_generation", 0) + 1


def page_donnees():
    entete("Données", "Importez un fichier CSV ou Excel, choisissez les colonnes puis validez le graphe.")
    st.markdown(
        '<p class="etapes">① Charger un fichier &nbsp;·&nbsp; ② Choisir les colonnes &nbsp;·&nbsp; ③ Valider le graphe</p>',
        unsafe_allow_html=True,
    )

    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))
        st.page_link(p_parcours, label="Ouvrir le parcours")

    exemples_dispos = {
        nom: fichier for nom, fichier in EXEMPLES.items() if (DOSSIER / fichier).exists()
    }

    gauche, droite = st.columns([1.15, 1.0], gap="large")
    with gauche:
        st.markdown("#### Importer un fichier")
        generation = st.session_state.get("upload_generation", 0)
        fichier = st.file_uploader(
            "Fichier CSV ou Excel", type=["csv", "txt", "tsv", "xlsx", "xls"],
            key=f"upload_fichier_{generation}",
        )
    with droite:
        st.markdown("#### Ou partir d'un exemple")
        if exemples_dispos:
            for i, nom in enumerate(exemples_dispos):
                actif = st.session_state.get("exemple") == nom
                st.button(
                    ("✓  " if actif else "") + nom,
                    key=f"exemple_{i}",
                    on_click=_choisir_exemple,
                    args=(nom, actif),
                )
            if st.session_state.get("exemple"):
                st.caption("Exemple actif — cliquez à nouveau pour le retirer.")
        else:
            st.caption("Aucun fichier d'exemple trouvé à côté de app.py.")

    # Le fichier importé est mémorisé : il survit à la navigation entre les pages
    sauvegarde = st.session_state.get("fichier_sauvegarde")
    if fichier is not None:
        nouveau = {"nom": fichier.name, "octets": fichier.getvalue()}
        if sauvegarde != nouveau:
            st.session_state.pop("mesures", None)
            st.session_state.pop("mesures_graphe", None)
        st.session_state["fichier_sauvegarde"] = nouveau
        if st.session_state.get("exemple"):
            st.session_state["exemple"] = None
        source = fichier
    elif sauvegarde:
        source = SimpleNamespace(
            name=sauvegarde["nom"], getvalue=lambda: sauvegarde["octets"]
        )
        st.caption(
            f"Fichier conservé : `{sauvegarde['nom']}` — il reste actif même après un "
            "changement de page. Déposez un autre fichier pour le remplacer."
        )
        st.button("Retirer ce fichier", key="retirer_fichier", on_click=_retirer_fichier)
    else:
        source = None

    exemple = st.session_state.get("exemple")

    texte = None
    contenu_excel = None
    nom_dataset = None

    if source is not None:
        brut = source.getvalue()
        nom_dataset = source.name
        if source.name.lower().endswith((".xlsx", ".xls")):
            contenu_excel = brut
        else:
            for encodage in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    texte = brut.decode(encodage)
                    break
                except UnicodeDecodeError:
                    continue
    elif exemple and exemple in exemples_dispos:
        nom_dataset = exemples_dispos[exemple]
        try:
            texte = (DOSSIER / nom_dataset).read_text(encoding="utf-8-sig")
        except OSError as exc:
            st.error(f"Impossible de lire l'exemple : {exc}")
            return

    if texte is None and contenu_excel is None:
        st.info(
            "Aucun fichier chargé : déposez un CSV ou un fichier Excel ci-dessus, "
            "ou choisissez un exemple prêt à l'emploi."
        )
        return

    try:
        if contenu_excel is not None:
            df = charge_excel(contenu_excel)
        else:
            separateur_auto = detecte_separateur(texte)
            with st.expander("Options de lecture (détection automatique)", expanded=False):
                separateur = st.selectbox(
                    "Séparateur",
                    SEPARATEURS,
                    index=SEPARATEURS.index(separateur_auto) if separateur_auto in SEPARATEURS else 0,
                    format_func=lambda s: NOMS_SEPARATEURS[s],
                )
                entete_fichier = st.checkbox(
                    "Première ligne = en-tête", value=entete_probable(texte, separateur)
                )
            df = charge_texte(texte, separateur, entete_fichier)
    except Exception as exc:
        st.error(f"Lecture impossible : {exc}")
        return

    if df is None or df.empty or df.shape[1] < 2:
        st.error("Le fichier doit contenir au moins deux colonnes : départ et arrivée.")
        return

    st.subheader("Aperçu des données")
    st.markdown(tableau_html(df.head(10)), unsafe_allow_html=True)
    st.caption(f"{len(df)} lignes chargées · {df.shape[1]} colonnes · source : `{nom_dataset}`")

    st.subheader("② Colonnes du graphe")
    colonnes = list(df.columns)
    defaut = devine_colonnes(df)
    index_u = colonnes.index(defaut[0]) if defaut and defaut[0] in colonnes else 0
    index_v = (
        colonnes.index(defaut[1])
        if defaut and defaut[1] in colonnes and len(colonnes) > 1
        else min(1, len(colonnes) - 1)
    )

    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        colonne_u = st.selectbox("Colonne de départ", colonnes, index=index_u)
    with c2:
        colonne_v = st.selectbox("Colonne d'arrivée", colonnes, index=index_v)
    with c3:
        oriente = st.checkbox(
            "Graphe orienté",
            value=bool(st.session_state.get("oriente", False)),
            help="Cochez si les arêtes ont un sens (u → v).",
        )

    if colonne_u == colonne_v:
        st.error("Les colonnes de départ et d'arrivée doivent être différentes.")
        return

    if defaut and defaut[2]:
        st.info(
            f"Colonne « {defaut[2]} » détectée comme poids. "
            "Le BFS ignore les poids : il minimise le nombre d'arêtes."
        )

    aretes = construit_aretes(df, colonne_u, colonne_v)
    if not aretes:
        st.error("Aucune arête valide : vérifiez les colonnes sélectionnées.")
        return

    st.subheader("③ Validation")
    G = graphe_rapide(aretes, oriente)
    composantes = (
        nx.number_connected_components(G) if not oriente
        else nx.number_weakly_connected_components(G)
    )
    cles = (
        {tuple(sorted((u, v), key=str)) for u, v in aretes} if not oriente else set(aretes)
    )
    doublons = len(aretes) - len(cles)
    boucles = sum(1 for u, v in aretes if u == v)

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        metrique(SVG_LIGNES, "Lignes lues", len(df), "dans le fichier")
    with m2:
        metrique(SVG_ARETES, "Arêtes valides", len(aretes), "après nettoyage")
    with m3:
        metrique(SVG_NOEUDS, "Nœuds", G.number_of_nodes(), "sommets distincts")
    with m4:
        metrique(SVG_NIVEAUX, "Composantes", composantes, "parties du graphe")

    if doublons:
        st.info(f"{doublons} arête(s) en double — un graphe simple n'en garde qu'une entre deux nœuds.")
    if boucles:
        st.warning(f"{boucles} boucle(s) sur un même nœud — ignorées par le moteur.")
    if composantes > 1:
        st.warning(
            f"Le graphe a {composantes} composantes déconnectées : certains nœuds seront "
            "inatteignables (cas géré par le BFS)."
        )

    if st.button("Valider et construire le graphe", type="primary"):
        st.session_state["aretes"] = aretes
        st.session_state["oriente"] = oriente
        st.session_state["nom_dataset"] = nom_dataset
        for cle in ("sel_source", "sel_cible", "sel_dispo", "num_graine"):
            st.session_state.pop(cle, None)
        st.session_state.pop("mesures", None)
        st.session_state.pop("mesures_graphe", None)
        st.session_state["flash"] = (
            f"Graphe prêt : {G.number_of_nodes()} nœuds, {len(aretes)} arêtes."
        )
        st.rerun()


# --------------------------------------------------------------------------- #
# Page : Parcours BFS
# --------------------------------------------------------------------------- #


def page_parcours():
    aretes = st.session_state.get("aretes")

    col_titre, col_action = st.columns([4, 1])
    with col_titre:
        entete("Parcours BFS", "Explorez votre graphe niveau par niveau avec le parcours en largeur.")
    with col_action:
        if st.button("Réinitialiser", icon=":material/refresh:", key="reset_parcours"):
            for cle in ("sel_source", "sel_cible", "sel_dispo", "num_graine"):
                st.session_state.pop(cle, None)
            st.rerun()

    if not aretes:
        st.warning("Aucun graphe chargé. Chargez d'abord vos données.")
        st.page_link(p_donnees, label="Aller à la page Données")
        return

    oriente = st.session_state.get("oriente", False)
    G = graphe_rapide(aretes, oriente)
    noeuds = sorted(G.nodes(), key=str)
    degres = dict(G.degree())
    depart_defaut = max(noeuds, key=lambda n: (degres.get(n, 0), str(n)))

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.2, 0.6])
        with c1:
            source = st.selectbox(
                "Sommet de départ", noeuds,
                index=noeuds.index(depart_defaut), key="sel_source",
            )
        with c2:
            cible_txt = st.selectbox(
                "Sommet cible", ["(aucune)"] + noeuds, key="sel_cible"
            )
        with c3:
            disposition = st.selectbox("Disposition du dessin", DISPOSITIONS, key="sel_dispo")
        with c4:
            graine = st.number_input("Graine", min_value=0, max_value=9999, value=42,
                                     step=1, key="num_graine")

    cible = None if cible_txt == "(aucune)" else cible_txt

    debut = time.perf_counter()
    try:
        resultat = bfs(aretes, source, cible, oriente=oriente)
    except ValueError as exc:
        st.error(str(exc))
        return
    duree_ms = (time.perf_counter() - debut) * 1000.0

    distance = resultat["distance"]
    niveaux = resultat["niveaux"]
    max_niveau = max(niveaux) if niveaux else 0

    st.write("")
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        metrique(SVG_NOEUDS, "Nœuds atteints", f"{len(distance)}",
                 f"sur {G.number_of_nodes()} nœuds")
    with m2:
        metrique(SVG_NIVEAUX, "Niveaux explorés", max_niveau, "du niveau 0 au dernier")
    with m3:
        if cible is None:
            valeur, sous = "—", "aucune cible choisie"
        else:
            d_cible = distance.get(cible)
            valeur = "∞" if d_cible is None else d_cible
            sous = "en nombre d'arêtes" if d_cible is not None else "nœud inatteignable"
        metrique(SVG_CIBLE, "Distance à la cible", valeur, sous)
    with m4:
        metrique(SVG_TEMPS, "Temps du BFS", f"{duree_ms:.2f} ms", "calcul local")

    if cible is not None:
        if resultat["chemin"]:
            chemin_texte = " → ".join(html.escape(str(s)) for s in resultat["chemin"])
            st.markdown(
                '<div class="bandeau">'
                '<span class="bandeau-etiquette">Plus court chemin</span>'
                f'<span class="bandeau-texte">{chemin_texte}</span>'
                '</div>',
                unsafe_allow_html=True,
            )
        else:
            st.warning("Aucun chemin entre le départ et la cible (nœuds déconnectés).")

    onglet_visu, onglet_distances = st.tabs(["Visualisation", "Distances"])

    with onglet_visu:
        with st.container(border=True):
            st.markdown(
                '<div class="panneau-ligne">'
                '<div>'
                '<div class="panneau-titre">Visualisation du graphe</div>'
                '<p class="panneau-sous">Couleurs par distance depuis le sommet de départ.</p>'
                '</div>'
                f'<span class="badge-info">{G.number_of_nodes()} nœuds · '
                f'{G.number_of_edges()} arêtes</span>'
                '</div>',
                unsafe_allow_html=True,
            )
            if G.number_of_nodes() > 1500:
                st.info(
                    "Graphe volumineux : le dessin est désactivé pour rester fluide. "
                    "Les métriques et la page Mesures restent disponibles."
                )
            else:
                if max_niveau == 0:
                    # Départ = cible (ou graphe réduit au départ) : pas de curseur possible
                    etape = 0
                    st.caption(
                        "Niveau 0 : seul le sommet de départ est atteint. "
                        "Si le départ et la cible sont identiques, choisissez une autre cible "
                        "pour voir le parcours s'étendre vague par vague."
                    )
                else:
                    etape = st.slider(
                        "Niveau affiché", 0, max_niveau, max_niveau,
                        help="Niveau 0 = départ ; chaque niveau = une nouvelle vague de découverte.",
                    )

                positions = calcule_positions(tuple(aretes), oriente, disposition, int(graine))
                figure = dessine_parcours(G, positions, resultat, etape, source, cible)
                st.pyplot(figure)
                plt.close(figure)

                frontiere = niveaux.get(etape, [])
                st.caption(
                    f"Niveau {etape} sur {max_niveau} — "
                    f"{len(frontiere)} nœud(s) dans le front de vague."
                )

                c_depart = PAL["vague"]
                c_cible = PAL["accent2"]
                c_vide = PAL["noeud_vide"]
                st.markdown(
                    '<div class="chips">'
                    f'<span class="chip"><span class="pastille" style="background:{c_depart}"></span>Départ</span>'
                    f'<span class="chip"><span class="pastille" style="background:{c_cible}"></span>Cible</span>'
                    '<span class="chip"><span class="pastille" style="background:#F59E0B"></span>Front de vague</span>'
                    '<span class="chip"><span class="pastille" style="background:#EF4444"></span>Plus court chemin</span>'
                    f'<span class="chip"><span class="pastille" style="background:{c_vide}"></span>Non atteint</span>'
                    '</div>',
                    unsafe_allow_html=True,
                )

                if frontiere:
                    puces = "".join(
                        f'<span class="chip">{html.escape(str(s))}</span>' for s in frontiere[:12]
                    )
                    reste = (
                        f'<span class="chip">+{len(frontiere) - 12}</span>'
                        if len(frontiere) > 12 else ""
                    )
                    st.markdown(
                        '<div class="chips">'
                        '<span class="chip"><span class="pastille" style="background:#F59E0B"></span>'
                        f'Front de vague · niveau {etape}</span>{puces}{reste}</div>',
                        unsafe_allow_html=True,
                    )

    with onglet_distances:
        with st.container(border=True):
            panneau("Distances depuis le sommet de départ",
                    "Nombre d'arêtes et prédécesseur de chaque nœud atteint.")
            tableau = pd.DataFrame(
                [
                    {
                        "Sommet": sommet,
                        "Distance": niveau,
                        "Prédécesseur": resultat["parent"].get(sommet)
                        if resultat["parent"].get(sommet) is not None
                        else "—",
                    }
                    for sommet, niveau in sorted(distance.items(), key=lambda x: (x[1], str(x[0])))
                ]
            )
            if len(distance) <= 300:
                st.markdown(tableau_html(tableau), unsafe_allow_html=True)
            else:
                st.info(
                    f"{len(distance)} nœuds atteints : tableau trop grand à afficher, "
                    "utilisez le téléchargement CSV."
                )
            st.download_button(
                "Télécharger les distances (CSV)",
                data=tableau.to_csv(index=False).encode("utf-8-sig"),
                file_name="distances_bfs.csv",
                mime="text/csv",
            )


# --------------------------------------------------------------------------- #
# Page : Mesures
# --------------------------------------------------------------------------- #


def page_mesures():
    entete(
        "Mesures",
        "Mesurez votre graphe importé, puis comparez le BFS à networkx sur des graphes aléatoires.",
    )

    # --- Mesures sur VOTRE graphe (changent avec chaque fichier importé) ---- #
    aretes = st.session_state.get("aretes")
    with st.container(border=True):
        panneau("Votre graphe", "Calcul sur le fichier importé — les résultats changent avec chaque CSV.")
        if not aretes:
            st.info("Aucun graphe chargé : importez un fichier dans la page Données, puis revenez ici.")
        else:
            oriente_graphe = st.session_state.get("oriente", False)
            Gc = graphe_rapide(aretes, oriente_graphe)
            nom_src = html.escape(str(st.session_state.get("nom_dataset", "")))
            st.caption(
                f"Source : `{nom_src}` · {Gc.number_of_nodes()} nœuds · "
                f"{Gc.number_of_edges()} arêtes."
            )
            if st.button("Mesurer ce graphe", type="primary", key="mesurer_charge"):
                with st.spinner("Mesure en cours…"):
                    st.session_state["mesures_graphe"] = mesure_graphe_charge(
                        aretes, oriente_graphe, repetitions=9
                    )
            res = st.session_state.get("mesures_graphe")
            if res:
                st.write("")
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    metrique(SVG_TEMPS, "BFS (votre graphe)", f"{res['bfs']:.3f} ms",
                             f"± {res['bfs_ec']:.3f} ms")
                with m2:
                    metrique(SVG_TEMPS, "networkx", f"{res['nx']:.3f} ms",
                             f"± {res['nx_ec']:.3f} ms")
                with m3:
                    rapport_charge = res["nx"] / res["bfs"] if res["bfs"] else 0.0
                    metrique(SVG_VITESSE, "Rapport nx / BFS", f"{rapport_charge:.2f}×",
                             "1× = performances égales")
                with m4:
                    metrique(
                        SVG_VALIDE, "Validation",
                        "OK" if res["identique"] else "Écart",
                        "distances identiques" if res["identique"] else "différence détectée",
                    )

                def _fmt(valeur):
                    return "—" if valeur != valeur else round(valeur, 3)

                tableau_cas = pd.DataFrame(
                    [
                        {"Cas": "Meilleur (cible voisine)", "Temps médian (ms)": _fmt(res["meilleur"])},
                        {"Cas": "Pire (cible absente)", "Temps médian (ms)": _fmt(res["pire"])},
                        {"Cas": "Parcours complet", "Temps médian (ms)": _fmt(res["complet"])},
                    ]
                )
                st.markdown(tableau_html(tableau_cas), unsafe_allow_html=True)
                st.caption(f"Sommet de départ choisi : `{res['depart']}` (degré maximal).")

    st.divider()

    # --- Comparaison sur graphes aléatoires (indépendante du fichier) ------- #
    st.markdown("#### Comparaison sur graphes aléatoires")
    st.caption(
        "Graine fixe 42 : ces mesures ne dépendent pas du fichier importé. "
        "Mêmes paramètres = mêmes résultats (reproductible)."
    )

    with st.container(border=True):
        c1, c2, c3 = st.columns([1.6, 1.1, 1.0])
        with c1:
            tailles_texte = st.text_input(
                "Tailles (sommets, séparées par des virgules)", "200, 500, 1000, 2000, 5000"
            )
        with c2:
            densite = st.slider("Probabilité d'arête", 0.001, 0.05, 0.01, 0.001, format="%.3f")
        with c3:
            repetitions = st.slider("Répétitions par taille", 3, 25, 5)
        clic = st.button("Lancer les mesures", type="primary")

    if clic:
        try:
            tailles = tuple(sorted({int(t) for t in tailles_texte.replace(" ", "").split(",") if t}))
        except ValueError:
            tailles = ()
            st.error("Tailles invalides : utilisez des nombres séparés par des virgules.")
        if tailles:
            with st.spinner("Mesures en cours…"):
                st.session_state["mesures"] = serie_mesures(tailles, densite, repetitions, 42)

    dfm = st.session_state.get("mesures")
    if dfm is None:
        st.info("Aucune mesure pour l'instant : réglez les paramètres puis lancez le calcul.")
        return

    derniere = dfm.iloc[-1]
    rapport = (
        derniere["bfs_median_ms"] / derniere["networkx_median_ms"]
        if derniere["networkx_median_ms"] else 0.0
    )
    st.write("")
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        metrique(SVG_TEMPS, "BFS médian", f"{derniere['bfs_median_ms']:.3f} ms",
                 f"n = {int(derniere['sommets'])}")
    with m2:
        metrique(SVG_TEMPS, "networkx médian", f"{derniere['networkx_median_ms']:.3f} ms",
                 f"n = {int(derniere['sommets'])}")
    with m3:
        metrique(SVG_VITESSE, "Rapport BFS / networkx", f"{rapport:.2f}×",
                 "1× = performances égales")
    with m4:
        valide = bool(dfm["identique"].all())
        metrique(SVG_VALIDE, "Validation", "OK" if valide else "Écart",
                 "distances identiques à networkx" if valide else "différence détectée")

    with st.container(border=True):
        panneau("Temps selon la taille", "Échelle log-log, temps médian sur plusieurs répétitions.")
        tableau = dfm[
            ["sommets", "aretes", "bfs_median_ms", "bfs_ecart_ms",
             "networkx_median_ms", "networkx_ecart_ms", "identique"]
        ].rename(
            columns={
                "sommets": "Sommets",
                "aretes": "Arêtes",
                "bfs_median_ms": "BFS médian (ms)",
                "bfs_ecart_ms": "Écart-type BFS (ms)",
                "networkx_median_ms": "networkx médian (ms)",
                "networkx_ecart_ms": "Écart-type networkx (ms)",
                "identique": "Identique à networkx",
            }
        )
        tableau["Identique à networkx"] = tableau["Identique à networkx"].map(
            {True: "Oui", False: "Non"}
        )
        st.markdown(tableau_html(tableau), unsafe_allow_html=True)
        figure = trace_mesures(dfm)
        st.pyplot(figure)
        plt.close(figure)

    with st.container(border=True):
        panneau("Meilleur cas, pire cas et parcours complet",
                "Cible voisine du départ, cible absente, et parcours sans cible.")
        cas = dfm[["sommets", "meilleur_ms", "complet_ms", "pire_ms"]].rename(
            columns={
                "sommets": "Sommets",
                "meilleur_ms": "Meilleur cas (ms)",
                "complet_ms": "Parcours complet (ms)",
                "pire_ms": "Pire cas (ms)",
            }
        )
        st.markdown(tableau_html(cas), unsafe_allow_html=True)
        figure = trace_cas(dfm)
        st.pyplot(figure)
        plt.close(figure)

    if bool(dfm["identique"].all()):
        st.success("Validation : les distances calculées sont identiques à celles de networkx.")
    else:
        st.error("Attention : les distances diffèrent de la référence networkx.")
    st.caption(
        "Pour la comparaison avec scipy et les exports PNG, lancez `py -m benchmark` "
        "dans un terminal."
    )


# --------------------------------------------------------------------------- #
# Page : Aide
# --------------------------------------------------------------------------- #


def page_aide():
    entete("Aide", "Principe de l'algorithme, complexité, code source des cas de test et formats.")

    onglet_principe, onglet_cas, onglet_cas_code, onglet_formats, onglet_code = st.tabs(
        ["Principe", "Complexité et cas", "Cas de test (code source)", "Formats de fichiers",
         "Code source du moteur"]
    )
    with onglet_principe:
        st.markdown(DOC_PRINCIPE)
    with onglet_cas:
        st.markdown(DOC_CAS)
    with onglet_cas_code:
        st.markdown(
            "Chaque scénario est mesuré avec le même harnais : un échauffement non "
            "chronométré, puis plusieurs répétitions dont on garde la **médiane** et "
            "l'**écart-type** (en millisecondes). La liste d'adjacence est construite "
            "*avant* la mesure, pour ne chronométrer que le parcours lui-même."
        )
        st.subheader("Le harnais de mesure")
        st.code(HARNAS_CODE, language="python")
        st.subheader("1. Meilleur cas")
        st.markdown(
            "La cible est un **voisin direct** du sommet de départ. L'arrêt anticipé "
            "coupe le parcours dès que la cible est découverte : seul le premier niveau "
            "est exploré, même si le graphe compte des milliers de sommets."
        )
        st.code(CAS_MEILLEUR_CODE, language="python")
        st.subheader("2. Pire cas")
        st.markdown(
            "La cible est **absente** du graphe. L'arrêt anticipé ne peut jamais se "
            "déclencher : le BFS explore tous les sommets et toutes les arêtes avant de "
            "conclure à l'échec. C'est le scénario le plus coûteux, en O(V + E)."
        )
        st.code(CAS_PIRE_CODE, language="python")
        st.subheader("3. Parcours complet")
        st.markdown(
            "Aucune cible (`cible=None`) : tout le graphe est visité. Sert de référence "
            "théorique : le meilleur cas doit être très rapide, le pire cas et le parcours "
            "complet quasi identiques (même volume de travail)."
        )
        st.code(CAS_COMPLET_CODE, language="python")
    with onglet_formats:
        st.markdown(DOC_FORMATS)
    with onglet_code:
        st.caption("Contenu de bfs.py — implémentation sans dépendance externe.")
        try:
            st.code((DOSSIER / "bfs.py").read_text(encoding="utf-8"), language="python")
        except OSError as exc:
            st.warning(f"Impossible de lire bfs.py : {exc}")

    pied()


# --------------------------------------------------------------------------- #
# Navigation
# --------------------------------------------------------------------------- #

p_accueil = st.Page(page_accueil, title="Accueil", icon=":material/home:", default=True)
p_donnees = st.Page(page_donnees, title="Données", icon=":material/database:")
p_parcours = st.Page(page_parcours, title="Parcours BFS", icon=":material/hub:")
p_mesures = st.Page(page_mesures, title="Mesures", icon=":material/speed:")
p_aide = st.Page(page_aide, title="Aide", icon=":material/help:")

st.markdown(CSS, unsafe_allow_html=True)
barre_laterale()
bouton_theme()
navigation = st.navigation([p_accueil, p_donnees, p_parcours, p_mesures, p_aide])
navigation.run()