"""graph_io.py — lecture des fichiers qui décrivent un graphe (liste d'arêtes).

Formats acceptés :
    - CSV / TXT / TSV avec n'importe quel séparateur parmi , ; tabulation |
    - Excel (.xlsx / .xls)
    - avec ou sans en-tête
    - deux colonnes (départ, arrivée) ou trois colonnes (départ, arrivée, poids)

Le poids est lu mais volontairement ignoré par le BFS : le parcours en largeur
minimise le nombre d'arêtes, pas la somme des poids.
"""

from __future__ import annotations

import io
from typing import List, Optional, Tuple

import pandas as pd

MOTS_SOURCE = {
    "source", "de", "depart", "départ", "origine", "from", "src", "u",
    "noeud", "nœud", "node", "start",
}
MOTS_CIBLE = {
    "target", "vers", "arrivee", "arrivée", "cible", "destination", "to",
    "dst", "v", "end", "sink",
}
MOTS_POIDS = {"poids", "weight", "distance", "cout", "coût", "cost", "w"}


def detecte_separateur(texte: str) -> str:
    """Devine le séparateur en comptant les occurrences sur la première ligne."""
    for ligne in texte.splitlines():
        if not ligne.strip():
            continue
        compte = {sep: ligne.count(sep) for sep in [",", ";", "\t", "|"]}
        meilleur = max(compte, key=compte.get)
        return meilleur if compte[meilleur] > 0 else ","
    return ","


def entete_probable(texte: str, separateur: str) -> bool:
    """Détecte un en-tête en cherchant des mots-clés connus sur la première ligne."""
    for ligne in texte.splitlines():
        if not ligne.strip():
            continue
        cellules = [c.strip().lower() for c in ligne.split(separateur)]
        if set(cellules) & MOTS_SOURCE and set(cellules) & MOTS_CIBLE:
            return True
        return len(set(cellules) & (MOTS_SOURCE | MOTS_CIBLE | MOTS_POIDS)) >= 2
    return True


def _colonnes_uniques(noms: List[str]) -> List[str]:
    """Renomme les doublons pour éviter les colonnes homonymes."""
    vus: dict[str, int] = {}
    sortie: List[str] = []
    for nom in noms:
        base = (nom or "colonne").strip() or "colonne"
        if base in vus:
            vus[base] += 1
            sortie.append(f"{base} ({vus[base]})")
        else:
            vus[base] = 0
            sortie.append(base)
    return sortie


def charge_texte(texte: str, separateur: str, entete: bool) -> pd.DataFrame:
    """Lit un contenu CSV/TXT déjà décodé et renvoie un DataFrame de chaînes."""
    df = pd.read_csv(
        io.StringIO(texte),
        sep=separateur,
        dtype=str,
        header=0 if entete else None,
        skipinitialspace=True,
        engine="python",
        keep_default_na=False,
    )
    if entete:
        noms = [
            str(c) if str(c).strip() and not str(c).lower().startswith("unnamed") else ""
            for c in df.columns
        ]
    else:
        noms = ["" for _ in range(df.shape[1])]
    noms = [nom or f"colonne {i + 1}" for i, nom in enumerate(noms)]
    df.columns = _colonnes_uniques(noms)
    df = df.astype(str).apply(lambda col: col.str.strip())
    df = df[(df != "").any(axis=1)].reset_index(drop=True)
    return df


def charge_excel(contenu: bytes) -> pd.DataFrame:
    """Lit un classeur Excel envoyé en mémoire."""
    df = pd.read_excel(io.BytesIO(contenu), dtype=str)
    noms = [
        str(c) if str(c).strip() and not str(c).lower().startswith("unnamed") else ""
        for c in df.columns
    ]
    noms = [nom or f"colonne {i + 1}" for i, nom in enumerate(noms)]
    df.columns = _colonnes_uniques(noms)
    df = df.astype(str).apply(lambda col: col.str.strip())
    # Ligne conservée si au moins une cellule est renseignée (ni vide, ni "nan")
    masque = (df != "") & (df != "nan")
    df = df[masque.any(axis=1)].reset_index(drop=True)
    return df


def _proportion_numerique(serie: pd.Series) -> float:
    if len(serie) == 0:
        return 0.0
    try:
        valeurs = pd.to_numeric(
            serie.astype(str).str.replace(",", ".", regex=False), errors="coerce"
        )
    except Exception:
        return 0.0
    return float(valeurs.notna().mean())


def devine_colonnes(df: pd.DataFrame):
    """Devine (colonne_départ, colonne_arrivée, colonne_poids_ou_None)."""
    colonnes = list(df.columns)
    if len(colonnes) < 2:
        return None
    poids: Optional[str] = None
    if len(colonnes) >= 3 and _proportion_numerique(df[colonnes[2]]) >= 0.9:
        poids = colonnes[2]
    return colonnes[0], colonnes[1], poids


def construit_aretes(df: pd.DataFrame, col_u: str, col_v: str) -> List[Tuple[str, str]]:
    """Transforme deux colonnes du tableau en liste d'arêtes propres."""
    aretes: List[Tuple[str, str]] = []
    for u, v in zip(df[col_u].astype(str), df[col_v].astype(str)):
        u, v = u.strip(), v.strip()
        if not u or not v or u.lower() == "nan" or v.lower() == "nan":
            continue
        aretes.append((u, v))
    return aretes