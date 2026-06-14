"""Expérience 07 — Cartographie readout de la puce entière.

L'exp. 02 limitée à 5 qubits, étendue à TOUS les qubits de la machine
(156 sur un Heron). Coût quantique dérisoire — 2 circuits — pour une vue
d'ensemble : distribution des erreurs, qubits morts ou dégradés, et
classement pour choisir les meilleurs qubits des prochaines expériences.

Usage : python experiments/07_chip_map.py [--target fake|ibm]
        [--backend NOM] [--shots N]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qiskit import QuantumCircuit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend


def marginal_error(counts: dict[str, int], qubit: int, prepared: str) -> float:
    total = sum(counts.values())
    return sum(n for bits, n in counts.items()
               if bits[-(qubit + 1)] != prepared) / total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--shots", type=int, default=8192)
    parser.add_argument("--qubits", type=int, default=None,
                        help="limite le nombre de qubits (utile sur fake : "
                             "Aer ne peut pas simuler 127 qubits)")
    args = parser.parse_args()

    backend = get_backend(args.target, args.backend)
    n = args.qubits or backend.num_qubits

    prep0 = QuantumCircuit(n)
    prep0.measure_all()
    prep1 = QuantumCircuit(n)
    prep1.x(range(n))
    prep1.measure_all()

    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend, initial_layout=list(range(n))
    )
    isa = pm.run([prep0, prep1])

    sampler = Sampler(mode=backend)
    job = sampler.run(isa, shots=args.shots)
    result = job.result()
    counts0 = result[0].data.meas.get_counts()
    counts1 = result[1].data.meas.get_counts()

    rows = []
    for q in range(n):
        p10 = marginal_error(counts0, q, "0")
        p01 = marginal_error(counts1, q, "1")
        rows.append({"qubit": q, "p10": p10, "p01": p01, "avg": (p10 + p01) / 2})

    avgs = np.array([r["avg"] for r in rows])
    by_avg = sorted(rows, key=lambda r: r["avg"])

    print(f"\nCartographie readout — {n} qubits, {args.shots} shots\n")
    print(f"  erreur moyenne : médiane {100 * np.median(avgs):.2f} %  "
          f"| moyenne {100 * avgs.mean():.2f} %")
    print(f"  asymétrie P(0|1) > P(1|0) : "
          f"{sum(1 for r in rows if r['p01'] > r['p10'])}/{n} qubits")
    for seuil in (0.02, 0.05, 0.10):
        bad = int((avgs > seuil).sum())
        print(f"  qubits > {100 * seuil:.0f} % d'erreur : {bad}")

    print("\n  5 meilleurs qubits :")
    for r in by_avg[:5]:
        print(f"    q{r['qubit']:3d} : {100 * r['avg']:5.2f} %")
    print("  5 pires qubits :")
    for r in by_avg[-5:]:
        print(f"    q{r['qubit']:3d} : {100 * r['avg']:5.2f} %")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "chip_readout_map",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "num_qubits": n,
        "qubits": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"chipmap_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
