"""Expérience 06 — Randomized benchmarking 2 qubits.

Même principe que l'exp. 04, mais avec des Cliffords à 2 qubits : chaque
Clifford se décompose en ~1.5 porte à deux qubits (CZ/ECR) en moyenne.
Comme les portes 2 qubits sont ~10x plus bruitées que les portes 1 qubit,
c'est CE chiffre qui limite la profondeur des circuits utilisables.

La paire de qubits doit être physiquement connectée (on prend la première
arête du coupling map si --pair n'est pas donné). Survie = P(00).
Pour d=4 : EPC = (3/4)·(1 - alpha).

Usage : python experiments/06_rb_2q.py [--target fake|ibm]
        [--backend NOM] [--pair Q1,Q2] [--shots N]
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

LENGTHS = [1, 10, 25, 50, 100, 200]
SEEDS_PER_LENGTH = 4


def rb2_circuit(length: int, rng: np.random.Generator) -> QuantumCircuit:
    qc = QuantumCircuit(QuantumRegister(2, "q"), ClassicalRegister(2, "meas"))
    net = Clifford(QuantumCircuit(2))
    for _ in range(length):
        c = random_clifford(2, seed=rng)
        qc.append(c.to_instruction(), [0, 1])
        net = net.compose(c)
        qc.barrier()
    qc.append(net.adjoint().to_instruction(), [0, 1])
    qc.measure([0, 1], [0, 1])
    return qc


def rb_decay(m, amp, alpha, offset):
    return amp * np.power(alpha, m) + offset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--pair", default=None,
                        help="paire physique connectée, ex: 0,1")
    parser.add_argument("--shots", type=int, default=1024)
    args = parser.parse_args()

    backend = get_backend(args.target, args.backend)
    if args.pair:
        pair = [int(x) for x in args.pair.split(",")]
    else:
        pair = list(backend.coupling_map.get_edges()[0])
    print(f"Paire physique : {pair}")

    rng = np.random.default_rng(42)
    circuits, meta = [], []
    for length in LENGTHS:
        for _ in range(SEEDS_PER_LENGTH):
            circuits.append(rb2_circuit(length, rng))
            meta.append(length)

    print(f"Génération : {len(circuits)} circuits, transpilation...")
    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend, initial_layout=pair
    )
    isa_circuits = pm.run(circuits)

    sampler = Sampler(mode=backend)
    job = sampler.run(isa_circuits, shots=args.shots)
    result = job.result()

    survival: dict[int, list[float]] = {m: [] for m in LENGTHS}
    for i, length in enumerate(meta):
        counts = result[i].data.meas.get_counts()
        survival[length].append(counts.get("00", 0) / sum(counts.values()))

    ms = np.array(LENGTHS, dtype=float)
    ps = np.array([np.mean(survival[m]) for m in LENGTHS])
    print(f"\nRB 2 qubits — cible {args.target}, paire {pair}, "
          f"{args.shots} shots\n")
    print("  longueur   survie P(00)")
    for m in LENGTHS:
        print(f"  {m:8d}   {np.mean(survival[m]):.4f}")

    alpha, epc = None, None
    try:
        popt, _ = curve_fit(
            rb_decay, ms, ps,
            p0=[0.75, 0.99, 0.25],
            bounds=([0.0, 0.5, 0.0], [1.0, 1.0, 1.0]),
            maxfev=10000,
        )
        alpha = float(popt[1])
        epc = 0.75 * (1 - alpha)
        print(f"\nalpha = {alpha:.5f}")
        print(f"EPC 2 qubits = {epc:.2e} par Clifford")
        print(f"~erreur par porte 2q (~1.5 CZ/Clifford) : {epc / 1.5:.2e}")
        print("(spec typique Heron CZ : ~2-3e-3)")
    except (RuntimeError, ValueError):
        print("\nFit KO — données trop bruitées ?")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "rb_2q",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "pair": pair,
        "shots": args.shots,
        "lengths": LENGTHS,
        "seeds_per_length": SEEDS_PER_LENGTH,
        "survival_by_length": {str(m): float(np.mean(survival[m])) for m in LENGTHS},
        "alpha": alpha,
        "epc": epc,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"rb2q_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
