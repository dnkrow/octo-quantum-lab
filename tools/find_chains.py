"""Construit deux chaînes de N qubits connectés à partir de la carte des
détunings (exp. 10) : une 'calme' (|détuning| minimal) et une 'bruyante'
(|détuning| maximal). Analyse locale, 0 s de QPU.

Recherche gloutonne avec redémarrages : depuis chaque qubit de départ, on
étend le chemin vers le voisin libre de meilleur score.

Usage : python tools/find_chains.py N [chemin/vers/detuning.json]
Sortie : les deux chaînes au format --layout (à coller dans l'exp. 08).
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def greedy_chain(adj, score, n_target, minimize):
    best_path, best_cost = None, None
    sign = 1 if minimize else -1
    for start in sorted(adj, key=lambda q: sign * score[q]):
        path, used = [start], {start}
        while len(path) < n_target:
            options = [v for v in adj[path[-1]] if v not in used]
            if not options:
                break
            nxt = min(options, key=lambda v: sign * score[v])
            path.append(nxt)
            used.add(nxt)
        if len(path) == n_target:
            cost = sum(score[q] for q in path)
            if best_cost is None or sign * cost < sign * best_cost:
                best_path, best_cost = path, cost
    return best_path, best_cost


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    n_target = int(sys.argv[1])
    if len(sys.argv) > 2:
        path = Path(sys.argv[2])
    else:
        candidates = sorted((ROOT / "results").glob("detuning_ibm_*.json"))
        if not candidates:
            sys.exit("Aucun detuning_ibm_*.json — lance l'exp. 10 d'abord.")
        path = candidates[-1]
    data = json.loads(path.read_text())

    det = np.abs(np.array(data["detunings_khz"]))
    adj = defaultdict(list)
    for a, b in data["coupling_edges"]:
        adj[a].append(b)
        adj[b].append(a)
    score = {q: det[q] for q in adj}

    quiet, quiet_cost = greedy_chain(adj, score, n_target, minimize=True)
    noisy, noisy_cost = greedy_chain(adj, score, n_target, minimize=False)

    for label, chain, cost in (("calme", quiet, quiet_cost),
                               ("bruyante", noisy, noisy_cost)):
        if chain is None:
            print(f"Chaîne {label} : introuvable à N={n_target}")
            continue
        mean = cost / n_target
        print(f"Chaîne {label}  (|détuning| moyen {mean:.1f} kHz) :")
        print(f"  --layout {','.join(str(q) for q in chain)}\n")


if __name__ == "__main__":
    main()
