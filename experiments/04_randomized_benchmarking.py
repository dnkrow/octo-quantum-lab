"""Expérience 04 — Randomized benchmarking (RB) 1 qubit.

Mesure l'erreur moyenne par porte Clifford, indépendamment des erreurs de
préparation et de lecture (SPAM). Principe : on applique m Cliffords
aléatoires suivis du Clifford inverse de leur produit — circuit
logiquement égal à l'identité. La probabilité de survie P(0) décroît en
A·alpha^m + B ; les erreurs SPAM sont absorbées dans A et B, et l'erreur
par Clifford vaut EPC = (1 - alpha)/2 pour 1 qubit.

Les 5 qubits tournent en parallèle avec des séquences indépendantes,
plusieurs séquences aléatoires (seeds) par longueur sont moyennées.

Usage : python experiments/04_randomized_benchmarking.py [--target fake|ibm]
        [--qubits N] [--shots N]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.quantum_info import Clifford, random_clifford
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend

LENGTHS = [1, 16, 64, 128, 256, 512]
SEEDS_PER_LENGTH = 4


def rb_circuit(n: int, length: int, rng: np.random.Generator) -> QuantumCircuit:
    qc = QuantumCircuit(QuantumRegister(n, "q"), ClassicalRegister(n, "meas"))
    identity = Clifford(QuantumCircuit(1))
    net = [identity] * n
    for _ in range(length):
        for q in range(n):
            c = random_clifford(1, seed=rng)
            qc.append(c.to_instruction(), [q])
            net[q] = net[q].compose(c)
        # Barrière entre couches : empêche le transpileur de simplifier la
        # séquence en identité (ce qu'elle est, logiquement).
        qc.barrier()
    for q in range(n):
        qc.append(net[q].adjoint().to_instruction(), [q])
    qc.measure(range(n), range(n))
    return qc


def marginal_prob(counts: dict[str, int], qubit: int, value: str) -> float:
    total = sum(counts.values())
    return sum(n for bits, n in counts.items() if bits[-(qubit + 1)] == value) / total


def rb_decay(m, amp, alpha, offset):
    return amp * np.power(alpha, m) + offset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--qubits", type=int, default=5)
    parser.add_argument("--shots", type=int, default=1024)
    args = parser.parse_args()

    n = args.qubits
    rng = np.random.default_rng(42)
    circuits, meta = [], []
    for length in LENGTHS:
        for seed_idx in range(SEEDS_PER_LENGTH):
            circuits.append(rb_circuit(n, length, rng))
            meta.append(length)

    print(f"Génération : {len(circuits)} circuits "
          f"({len(LENGTHS)} longueurs x {SEEDS_PER_LENGTH} seeds), "
          f"transpilation en cours...")
    backend = get_backend(args.target, args.backend)
    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend, initial_layout=list(range(n))
    )
    isa_circuits = pm.run(circuits)

    sampler = Sampler(mode=backend)
    job = sampler.run(isa_circuits, shots=args.shots)
    result = job.result()

    # Survie moyenne par (longueur, qubit), moyennée sur les seeds.
    survival: dict[int, list[list[float]]] = {m: [] for m in LENGTHS}
    for i, length in enumerate(meta):
        counts = result[i].data.meas.get_counts()
        survival[length].append([marginal_prob(counts, q, "0") for q in range(n)])

    print(f"\nRB 1 qubit — cible {args.target}, {args.shots} shots\n")
    print("  qubit    alpha       EPC (erreur/Clifford)")
    rows = []
    for q in range(n):
        ms = np.array(LENGTHS, dtype=float)
        ps = np.array([np.mean([s[q] for s in survival[m]]) for m in LENGTHS])
        try:
            popt, _ = curve_fit(
                rb_decay, ms, ps,
                p0=[0.5, 0.999, 0.5],
                bounds=([0.0, 0.8, 0.0], [1.0, 1.0, 1.0]),
                maxfev=10000,
            )
            alpha = float(popt[1])
            epc = (1 - alpha) / 2
            print(f"  {q:5d}   {alpha:.5f}    {epc:.2e}")
        except (RuntimeError, ValueError):
            alpha, epc = None, None
            print(f"  {q:5d}   (fit KO)")
        rows.append({
            "qubit": q, "alpha": alpha, "epc": epc,
            "survival_by_length": {str(m): np.mean([s[q] for s in survival[m]])
                                   for m in LENGTHS},
        })

    epcs = [r["epc"] for r in rows if r["epc"] is not None]
    if epcs:
        med = sorted(epcs)[len(epcs) // 2]
        print(f"\nEPC médian : {med:.2e} "
              "(spec typique Heron 1 qubit : ~2-3e-4)")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "rb_1q",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "lengths": LENGTHS,
        "seeds_per_length": SEEDS_PER_LENGTH,
        "qubits": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"rb1q_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
