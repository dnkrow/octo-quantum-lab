"""Expérience 01 — État de Bell : le 'hello world' quantique.

Prépare l'état intriqué (|00> + |11>)/sqrt(2) et mesure. Sur une machine
parfaite on n'observe que '00' et '11' à 50/50. Tout ce qui sort en '01'
ou '10' est une signature du bruit (portes imparfaites + erreurs de lecture).

Usage : python experiments/01_bell.py [--target ideal|fake|ibm] [--shots N]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qiskit import QuantumCircuit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--shots", type=int, default=4096)
    args = parser.parse_args()

    qc = QuantumCircuit(2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure_all()

    backend = get_backend(args.target, args.backend)
    pm = generate_preset_pass_manager(optimization_level=1, backend=backend)
    isa_circuit = pm.run(qc)

    sampler = Sampler(mode=backend)
    job = sampler.run([isa_circuit], shots=args.shots)
    counts = job.result()[0].data.meas.get_counts()

    total = sum(counts.values())
    good = counts.get("00", 0) + counts.get("11", 0)
    print(f"\nCible : {args.target} — {args.shots} shots")
    for bitstring in sorted(counts):
        pct = 100 * counts[bitstring] / total
        print(f"  {bitstring} : {counts[bitstring]:5d}  ({pct:5.2f} %)")
    print(f"\nFidélité brute P(00)+P(11) : {100 * good / total:.2f} %")
    print("(100 % = machine parfaite ; l'écart mesure le bruit cumulé)")


if __name__ == "__main__":
    main()
