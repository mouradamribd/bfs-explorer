"""Mesures de temps reproductibles pour le rapport de BFS.

Sorties dans resultats/ :
    mesures.csv         temps BFS / networkx / scipy selon la taille
    cas.csv             meilleur cas, pire cas, parcours complet
    courbe_mesures.png
    courbe_cas.png

Usage :
    python benchmark.py
    python benchmark.py --tailles 200,1000,5000 --repetitions 9 --densite 0.02
"""

from __future__ import annotations

import argparse
import csv
import statistics
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx

from bfs import bfs, construit_adjacence

try:
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import breadth_first_order

    SCIPY_DISPONIBLE = True
except ImportError:
    SCIPY_DISPONIBLE = False

SORTIE = Path(__file__).resolve().parent / "resultats"


def chronometre(fonction, repetitions: int):
    """Échauffement, puis médiane et écart-type en millisecondes."""
    fonction()
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        fonction()
        temps.append((time.perf_counter() - debut) * 1000.0)
    return statistics.median(temps), statistics.pstdev(temps)


def matrice_creuse(graphe):
    """Matrice d'adjacence creuse (pour scipy)."""
    noeuds = list(graphe.nodes())
    index = {n: i for i, n in enumerate(noeuds)}
    lignes, colonnes, valeurs = [], [], []
    for u, v in graphe.edges():
        lignes += [index[u], index[v]]
        colonnes += [index[v], index[u]]
        valeurs += [1.0, 1.0]
    return csr_matrix(
        (valeurs, (lignes, colonnes)), shape=(len(noeuds), len(noeuds))
    )


def ecrit_csv(chemin: Path, lignes) -> None:
    if not lignes:
        return
    with chemin.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=list(lignes[0].keys()))
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def main() -> None:
    parseur = argparse.ArgumentParser(description="Mesures de temps du parcours en largeur")
    parseur.add_argument("--tailles", default="200,500,1000,2000,5000")
    parseur.add_argument("--repetitions", type=int, default=7)
    parseur.add_argument("--densite", type=float, default=0.01)
    args = parseur.parse_args()

    tailles = [int(t) for t in args.tailles.split(",") if t.strip()]
    SORTIE.mkdir(exist_ok=True)

    mesures = []
    cas = []

    for n in tailles:
        graphe = nx.gnp_random_graph(n, args.densite, seed=42)
        aretes = list(graphe.edges())
        # Adjacence construite HORS chronométrage : networkx et scipy partent eux
        # aussi d'une structure déjà prête, sinon la comparaison serait biaisée.
        adjacence = construit_adjacence(aretes)

        mediane_bfs, ecart_bfs = chronometre(
            lambda a=aretes, ad=adjacence: bfs(a, 0, adjacence=ad), args.repetitions
        )
        mediane_nx, ecart_nx = chronometre(
            lambda g=graphe: nx.single_source_shortest_path_length(g, 0), args.repetitions
        )

        ligne = {
            "sommets": n,
            "aretes": len(aretes),
            "bfs_median_ms": round(mediane_bfs, 4),
            "bfs_ecart_ms": round(ecart_bfs, 4),
            "networkx_median_ms": round(mediane_nx, 4),
            "networkx_ecart_ms": round(ecart_nx, 4),
        }

        reference = dict(nx.single_source_shortest_path_length(graphe, 0))
        ligne["distances_identiques"] = dict(bfs(aretes, 0)["distance"]) == reference

        if SCIPY_DISPONIBLE:
            matrice = matrice_creuse(graphe)
            mediane_sp, ecart_sp = chronometre(
                lambda mat=matrice: breadth_first_order(
                    mat, 0, directed=False, return_predecessors=False
                ),
                args.repetitions,
            )
            ligne["scipy_median_ms"] = round(mediane_sp, 4)
            ligne["scipy_ecart_ms"] = round(ecart_sp, 4)

        mesures.append(ligne)

        # Meilleur cas : la cible est un voisin direct et l'arrêt anticipé coupe tout
        voisins = list(graphe.neighbors(0))
        if voisins:
            mediane_bon, ecart_bon = chronometre(
                lambda a=aretes, c=voisins[0], ad=adjacence: bfs(a, 0, c, adjacence=ad),
                args.repetitions * 5,
            )
            cas.append(
                {
                    "sommets": n,
                    "cas": "meilleur (cible voisine)",
                    "median_ms": round(mediane_bon, 4),
                    "ecart_ms": round(ecart_bon, 4),
                }
            )

        # Pire cas : cible absente, tout le graphe est exploré
        mediane_pire, ecart_pire = chronometre(
            lambda a=aretes, ad=adjacence: bfs(a, 0, "absent", adjacence=ad),
            args.repetitions * 2,
        )
        cas.append(
            {
                "sommets": n,
                "cas": "pire (cible absente)",
                "median_ms": round(mediane_pire, 4),
                "ecart_ms": round(ecart_pire, 4),
            }
        )

        # Parcours complet, sans arrêt anticipé
        mediane_total, ecart_total = chronometre(
            lambda a=aretes, ad=adjacence: bfs(a, 0, None, adjacence=ad),
            args.repetitions,
        )
        cas.append(
            {
                "sommets": n,
                "cas": "parcours complet",
                "median_ms": round(mediane_total, 4),
                "ecart_ms": round(ecart_total, 4),
            }
        )

        print(
            f"n={n:>6}  arêtes={len(aretes):>7}  "
            f"BFS={mediane_bfs:8.3f} ms  networkx={mediane_nx:8.3f} ms"
            + (f"  scipy={ligne['scipy_median_ms']:8.3f} ms" if SCIPY_DISPONIBLE else "")
        )

    ecrit_csv(SORTIE / "mesures.csv", mesures)
    ecrit_csv(SORTIE / "cas.csv", cas)

    # Courbe principale ----------------------------------------------------- #
    figure, axe = plt.subplots(figsize=(7.5, 4.8))
    axe.loglog(
        [m["sommets"] for m in mesures],
        [m["bfs_median_ms"] for m in mesures],
        "o-",
        label="BFS pur Python",
    )
    axe.loglog(
        [m["sommets"] for m in mesures],
        [m["networkx_median_ms"] for m in mesures],
        "s-",
        label="networkx (référence)",
    )
    if SCIPY_DISPONIBLE:
        axe.loglog(
            [m["sommets"] for m in mesures],
            [m["scipy_median_ms"] for m in mesures],
            "^-",
            label="scipy (moteur C)",
        )
    axe.set_xlabel("Nombre de sommets n")
    axe.set_ylabel("Temps médian (ms)")
    axe.set_title("BFS : temps d'exécution selon la taille (log-log)")
    axe.grid(True, which="both", linestyle=":", alpha=0.5)
    axe.legend()
    figure.tight_layout()
    figure.savefig(SORTIE / "courbe_mesures.png", dpi=160)
    plt.close(figure)

    # Courbe des cas -------------------------------------------------------- #
    styles = {
        "meilleur (cible voisine)": "o-",
        "parcours complet": "s-",
        "pire (cible absente)": "^-",
    }
    figure, axe = plt.subplots(figsize=(7.5, 4.8))
    for etiquette, style in styles.items():
        points = [ligne for ligne in cas if ligne["cas"] == etiquette]
        if points:
            axe.loglog(
                [p["sommets"] for p in points],
                [max(p["median_ms"], 1e-4) for p in points],
                style,
                label=etiquette,
            )
    axe.set_xlabel("Nombre de sommets n")
    axe.set_ylabel("Temps médian (ms)")
    axe.set_title("Meilleur cas, pire cas et parcours complet")
    axe.grid(True, which="both", linestyle=":", alpha=0.5)
    axe.legend()
    figure.tight_layout()
    figure.savefig(SORTIE / "courbe_cas.png", dpi=160)
    plt.close(figure)

    print(f"\nRésultats écrits dans {SORTIE}")


if __name__ == "__main__":
    main()