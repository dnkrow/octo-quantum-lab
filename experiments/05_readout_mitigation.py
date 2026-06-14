"""Expérience 05 — Mitigation des erreurs de lecture (readout).

On mesure la matrice de confusion de chaque qubit (comme l'exp. 02), puis
on l'inverse pour corriger a posteriori la distribution mesurée d'un
circuit cible — ici l'état de Bell de l'exp. 01.

M[i][j] = P(lire i | préparé j). La distribution vraie s'obtient par
p_vrai = M^-1 · p_mesuré (avec clipping des probabilités négatives dues au
bruit statistique, puis renormalisation). Mitigation 'tensorée' : on
suppose les erreurs de lecture indépendantes entre qubits.

Tout passe dans UN seul job (3 circuits) pour que la calibration et la
mesure cible voient le même état de la machine.

Usage : python experiments/05_readout_mitigation.py [--target fake|ibm]
        [--shots N]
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

N = 2  # état de Bell : 2 qubits


def counts_to_probs(counts: dict[str, int], n: int) -> np.ndarray:
    total = sum(counts.values())
    p = np.zeros(2**n)
    for bits, c in counts.items():
        p[int(bits, 2)] = c / total
    return p


def confusion_matrix_1q(counts0: dict, counts1: dict, qubit: int) -> np.ndarray:
    """Matrice 2x2 : colonnes = état préparé, lignes = état lu."""
    def p_read(counts, value):
        total = sum(counts.values())
        return sum(c for bits, c in counts.items()
                   if bits[-(qubit + 1)] == value) / total
    p00 = p_read(counts0, "0")  # P(lire 0 | préparé 0)
    p11 = p_read(counts1, "1")  # P(lire 1 | préparé 1)
    return np.array([[p00, 1 - p11], [1 - p00, p11]])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--shots", type=int, default=8192)
    args = parser.parse_args()

    prep0 = QuantumCircuit(N)
    prep0.measure_all()
    prep1 = QuantumCircuit(N)
    prep1.x(range(N))
    prep1.measure_all()
    bell = QuantumCircuit(N)
    bell.h(0)
    bell.cx(0, 1)
    bell.measure_all()

    backend = get_backend(args.target, args.backend)
    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend, initial_layout=list(range(N))
    )
    isa = pm.run([prep0, prep1, bell])

    sampler = Sampler(mode=backend)
    job = sampler.run(isa, shots=args.shots)
    result = job.result()
    counts0 = result[0].data.meas.get_counts()
    counts1 = result[1].data.meas.get_counts()
    counts_bell = result[2].data.meas.get_counts()

    # Matrice de confusion complète = produit tensoriel des matrices 1 qubit
    # (index du bitstring 'q1q0' = 2*b1 + b0, d'où kron(M1, M0)).
    m0 = confusion_matrix_1q(counts0, counts1, 0)
    m1 = confusion_matrix_1q(counts0, counts1, 1)
    m_full = np.kron(m1, m0)

    p_raw = counts_to_probs(counts_bell, N)
    p_mit = np.linalg.solve(m_full, p_raw)
    p_mit = np.clip(p_mit, 0, None)
    p_mit /= p_mit.sum()

    labels = [format(i, f"0{N}b") for i in range(2**N)]
    print(f"\nMitigation readout — cible {args.target}, {args.shots} shots")
    print(f"Erreur readout q0 : P(1|0)={m0[1, 0]:.4f}  P(0|1)={m0[0, 1]:.4f}")
    print(f"Erreur readout q1 : P(1|0)={m1[1, 0]:.4f}  P(0|1)={m1[0, 1]:.4f}\n")
    print("  état    brut       mitigé")
    for i, lab in enumerate(labels):
        print(f"  {lab}   {p_raw[i]:8.4f}   {p_mit[i]:8.4f}")

    fid_raw = p_raw[0] + p_raw[3]
    fid_mit = p_mit[0] + p_mit[3]
    print(f"\nFidélité Bell P(00)+P(11) : {100 * fid_raw:.2f} % (brut) "
          f"-> {100 * fid_mit:.2f} % (mitigé)")
    print("Le résidu après mitigation = erreurs de portes + décohérence,")
    print("que la correction de lecture ne peut pas toucher.")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "readout_mitigation_bell",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "confusion_q0": m0.tolist(),
        "confusion_q1": m1.tolist(),
        "bell_raw": dict(zip(labels, p_raw.tolist())),
        "bell_mitigated": dict(zip(labels, p_mit.tolist())),
        "fidelity_raw": fid_raw,
        "fidelity_mitigated": fid_mit,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"mitigation_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
