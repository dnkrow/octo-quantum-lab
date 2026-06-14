"""Expérience 02 — Calibration des erreurs de lecture (readout).

Première vraie mesure de caractérisation : pour chaque qubit, on prépare
|0> puis |1>, on mesure, et on compte les erreurs d'assignation :
  - P(1|0) : probabilité de lire 1 alors qu'on a préparé 0
  - P(0|1) : probabilité de lire 0 alors qu'on a préparé 1 (souvent pire,
             car le qubit peut relaxer vers |0> pendant la lecture)

Deux circuits suffisent : tout-|0> et tout-|1>, puis on marginalise par qubit.
Les résultats sont sauvés en JSON dans results/ pour suivi dans le temps.

Usage : python experiments/02_readout_calibration.py [--target fake|ibm]
        [--qubits N] [--shots N]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qiskit import QuantumCircuit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend


def marginal_error(counts: dict[str, int], qubit: int, prepared: str) -> float:
    """Taux d'erreur du qubit donné : lecture != état préparé.

    Les bitstrings Qiskit sont little-endian : le qubit i est le caractère
    en position -(i+1).
    """
    total = sum(counts.values())
    wrong = sum(
        n for bits, n in counts.items() if bits[-(qubit + 1)] != prepared
    )
    return wrong / total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--qubits", type=int, default=5)
    parser.add_argument("--layout", default=None,
                        help="qubits physiques à mesurer, ex: 6,12,87,54,134")
    parser.add_argument("--shots", type=int, default=8192)
    args = parser.parse_args()

    layout = ([int(x) for x in args.layout.split(",")] if args.layout
              else list(range(args.qubits)))
    n = len(layout)
    prep0 = QuantumCircuit(n)
    prep0.measure_all()
    prep1 = QuantumCircuit(n)
    prep1.x(range(n))
    prep1.measure_all()

    backend = get_backend(args.target, args.backend)
    # Layout explicite : les taux mesurés correspondent à des qubits
    # physiques identifiables.
    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend, initial_layout=layout
    )
    isa_circuits = pm.run([prep0, prep1])

    sampler = Sampler(mode=backend)
    job = sampler.run(isa_circuits, shots=args.shots)
    result = job.result()
    counts0 = result[0].data.meas.get_counts()
    counts1 = result[1].data.meas.get_counts()

    rows = []
    print(f"\nCalibration readout — cible {args.target}, "
          f"{n} qubits, {args.shots} shots\n")
    print("  qubit   P(1|0)     P(0|1)     erreur moyenne")
    for q in range(n):
        phys = layout[q]
        p10 = marginal_error(counts0, q, "0")
        p01 = marginal_error(counts1, q, "1")
        avg = (p10 + p01) / 2
        rows.append({"qubit": phys, "p10": p10, "p01": p01, "avg": avg})
        print(f"  {phys:5d}   {p10:8.4f}   {p01:8.4f}   {avg:8.4f}")

    worst = max(rows, key=lambda r: r["avg"])
    print(f"\nPire qubit : {worst['qubit']} "
          f"(erreur moyenne {100 * worst['avg']:.2f} %)")
    if all(r["avg"] == 0 for r in rows):
        print("Aucune erreur — normal sur cible 'ideal'.")
    else:
        asym = sum(1 for r in rows if r["p01"] > r["p10"])
        print(f"Asymétrie P(0|1) > P(1|0) sur {asym}/{n} qubits "
              "(relaxation T1 pendant la lecture).")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "readout_calibration",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "qubits": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"readout_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
