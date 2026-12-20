"""
bfs.py — Parcours en largeur (Breadth-First Search).

Implémentation pédagogique sur un graphe non pondéré, sans dépendance
externe (bibliothèque standard uniquement).

Fonction principale
-------------------
bfs(aretes, source, cible=None, oriente=False, arret_anticipe=True, adjacence=None)

    aretes         : liste de couples (u, v), sommets en chaînes ou en entiers
    source         : sommet de départ
    cible          : sommet recherché (None pour parcourir tout le graphe)
    oriente        : True si les arêtes sont orientées
    arret_anticipe : s'arrêter dès que la cible est atteinte
    adjacence      : liste d'adjacence déjà construite (facultatif) ; la fournir
                     permet de chronométrer le seul parcours, sans reconstruction

Renvoie un dictionnaire avec :
    adjacence  : liste d'adjacence utilisée
    distance   : {sommet: nombre d'arêtes depuis la source}
    parent     : {sommet: prédécesseur sur le plus court chemin}
    ordre      : ordre de découverte des sommets
    niveaux    : {niveau: [sommets découverts à ce niveau]}
    chemin     : plus court chemin source -> cible (liste) ou None
    trouve     : True si la cible a été atteinte (ou si cible vaut None)

Complexité : O(V + E) en temps, O(V) en mémoire.
"""

from __future__ import annotations

from collections import deque
from typing import Dict, Hashable, Iterable, List, Optional, Tuple


def construit_adjacence(
    aretes: Iterable[Tuple[Hashable, Hashable]],
    oriente: bool = False,
) -> Dict[Hashable, List[Hashable]]:
    """Construit une liste d'adjacence triée.

    Le tri des voisins garantit un parcours déterministe : deux exécutions
    successives explorent les sommets dans le même ordre, ce qui est
    indispensable pour comparer des mesures de temps.
    """
    adjacence: Dict[Hashable, List[Hashable]] = {}
    for u, v in aretes:
        if u == v:
            continue  # une boucle sur soi-même n'apporte rien au parcours
        adjacence.setdefault(u, [])
        adjacence.setdefault(v, [])
        adjacence[u].append(v)
        if not oriente:
            adjacence[v].append(u)
    for voisins in adjacence.values():
        voisins.sort(key=str)
    return adjacence


def bfs(
    aretes: Iterable[Tuple[Hashable, Hashable]],
    source: Hashable,
    cible: Optional[Hashable] = None,
    oriente: bool = False,
    arret_anticipe: bool = True,
    adjacence: Optional[Dict[Hashable, List[Hashable]]] = None,
) -> dict:
    """Parcours en largeur depuis `source`, avec file (FIFO)."""
    if adjacence is None:
        adjacence = construit_adjacence(aretes, oriente)

    if source not in adjacence:
        raise ValueError(f"Le sommet de départ {source!r} n'apparaît dans aucune arête.")

    distance: Dict[Hashable, int] = {source: 0}
    parent: Dict[Hashable, Optional[Hashable]] = {source: None}
    ordre: List[Hashable] = [source]
    file = deque([source])

    def atteinte() -> bool:
        return arret_anticipe and cible is not None and cible in distance

    while file and not atteinte():
        u = file.popleft()
        for v in adjacence[u]:
            if v in distance:
                continue
            distance[v] = distance[u] + 1
            parent[v] = u
            ordre.append(v)
            file.append(v)
            if arret_anticipe and cible is not None and v == cible:
                file.clear()
                break

    niveaux: Dict[int, List[Hashable]] = {}
    for sommet in ordre:
        niveaux.setdefault(distance[sommet], []).append(sommet)

    chemin = None
    if cible is not None and cible in distance:
        chemin = []
        courant: Optional[Hashable] = cible
        while courant is not None:
            chemin.append(courant)
            courant = parent[courant]
        chemin.reverse()

    return {
        "adjacence": adjacence,
        "distance": distance,
        "parent": parent,
        "ordre": ordre,
        "niveaux": niveaux,
        "chemin": chemin,
        "trouve": cible is None or cible in distance,
    }


if __name__ == "__main__":
    # Petit auto-test rapide : python bfs.py
    aretes = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("D", "E")]
    resultat = bfs(aretes, "A", "E")
    print("Distances :", resultat["distance"])
    print("Chemin A -> E :", " -> ".join(resultat["chemin"]))
