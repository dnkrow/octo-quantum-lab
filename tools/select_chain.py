"""Sélection de chaîne par score composite — solution proposée au problème
du choix de qubits pour l'intrication profonde (cf. RESEARCH.md test 4 :
ni le transpileur ni le détuning seul ne sont optimaux).

Score d'un chemin = somme(erreur 2q par arête)            [dominant]
                  + somme(erreur readout par qubit)        [pèse 2 mesures]
                  + gamma * somme(|détuning| kHz)          [phase, faible]

Les erreurs de portes et de readout viennent des données de calibration
IBM (backend.target — gratuit, 0 s de QPU) ; le détuning vient de notre
carte mesurée (exp. 10). Recherche gloutonne multi-départs.

Usage : python tools/select_chain.py N [--backend ibm_marrakesh]
        [--gamma 0.0001]
Sortie : la chaîne au format --layout pour l'exp. 11.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.backends import get_backend


def load_detunings() -> list[float]:
    candidates = sorted((ROOT / "results").glob("detuning_ibm_*.json"))
    if not candidates:
        return []
    return json.loads(candidates[-1].read_text())["detunings_khz"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("length", type=int)
    parser.add_argument("--backend", default="ibm_marrakesh")
    parser.add_argument("--gamma", type=float, default=0.0001,
                        help="poids du détuning (erreur équiv. par kHz)")
    args = parser.parse_args()

    backend = get_backend("ibm", args.backend)
    target = backend.target
    gate_2q = next(g for g in ("cz", "ecr", "cx") if g in target.operation_names)

    edge_err, adj = {}, defaultdict(list)
    for qargs, props in target[gate_2q].items():
        if len(qargs) == 2 and props is not None and props.error is not None:
            a, b = qargs
            edge_err[(a, b)] = edge_err[(b, a)] = props.error
            adj[a].append(b)
            adj[b].append(a)

    meas_err = {}
    for qargs, props in target["measure"].items():
        meas_err[qargs[0]] = props.error if props and props.error else 0.0

    det = load_detunings()

    def node_cost(q: int) -> float:
        d = abs(det[q]) if q < len(det) else 0.0
        return meas_err.get(q, 0.0) + args.gamma * d

    best_path, best_cost = None, None
    for start in adj:
        path, used, cost = [start], {start}, node_cost(start)
        while len(path) < args.length:
            options = [v for v in adj[path[-1]] if v not in used]
            if not options:
                break
            nxt = min(options,
                      key=lambda v: edge_err[(path[-1], v)] + node_cost(v))
            cost += edge_err[(path[-1], nxt)] + node_cost(nxt)
            path.append(nxt)
            used.add(nxt)
        if len(path) == args.length and (best_cost is None or cost < best_cost):
            best_path, best_cost = path, cost

    if best_path is None:
        sys.exit(f"Aucun chemin de longueur {args.length} trouvé.")
    mean_2q = sum(edge_err[(a, b)] for a, b in zip(best_path, best_path[1:])) \
        / (args.length - 1)
    mean_meas = sum(meas_err.get(q, 0) for q in best_path) / args.length
    mean_det = (sum(abs(det[q]) for q in best_path) / args.length) if det else 0
    print(f"Chaîne composite ({gate_2q} moyen {mean_2q:.2e}, "
          f"readout moyen {mean_meas:.2e}, |détuning| moyen {mean_det:.1f} kHz) :")
    print(f"  --layout {','.join(str(q) for q in best_path)}")


if __name__ == "__main__":
    main()
