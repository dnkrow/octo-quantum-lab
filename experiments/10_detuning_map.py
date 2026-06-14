"""Expérience 10 — Carte des détunings de la puce entière (Ramsey parallèle).

Ramsey simultané sur tous les qubits : sx partout, délai variable, lecture
de phase en base X puis Y. La pente de phase de chaque qubit donne son
détuning individuel (dérive vs fréquence calibrée).

Systématique assumé : tous les voisins sont en superposition pendant la
mesure, donc le ZZ résiduel (mesuré à 2–6 kHz en exp. 09) contamine
légèrement chaque détuning. Acceptable : on cherche des dizaines de kHz.
Limite d'aliasing : ~±125 kHz (saut de phase max entre délais consécutifs).

Le JSON de sortie inclut les arêtes du coupling map pour permettre la
construction hors-ligne de chaînes (tools/find_chains.py).

Usage : python experiments/10_detuning_map.py [--target fake|ibm]
        [--backend NOM] [--qubits N] [--shots N]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend

DELAYS_US = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0]


def ramsey_all(n: int, delay_us: float, basis: str) -> QuantumCircuit:
    qc = QuantumCircuit(QuantumRegister(n, "q"), ClassicalRegister(n, "meas"))
    qc.sx(range(n))
    qc.delay(delay_us, range(n), unit="us")
    if basis == "y":
        qc.sdg(range(n))
    qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


def expval(counts: dict[str, int], k: int) -> float:
    total = sum(counts.values())
    plus = sum(c for bits, c in counts.items() if bits[-(k + 1)] == "0")
    return 2 * plus / total - 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--qubits", type=int, default=None,
                        help="limite le nombre de qubits (obligatoire sur fake)")
    parser.add_argument("--shots", type=int, default=2048)
    args = parser.parse_args()

    backend = get_backend(args.target, args.backend)
    n = args.qubits or backend.num_qubits

    circuits, meta = [], []
    for d in DELAYS_US:
        for basis in ("x", "y"):
            circuits.append(ramsey_all(n, d, basis))
            meta.append((d, basis))

    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend,
        initial_layout=list(range(n)), scheduling_method="asap",
    )
    isa = pm.run(circuits)

    sampler = Sampler(mode=backend)
    job = sampler.run(isa, shots=args.shots)
    result = job.result()

    ev = {}
    for i, (d, basis) in enumerate(meta):
        counts = result[i].data.meas.get_counts()
        for q in range(n):
            ev[(d, basis, q)] = expval(counts, q)

    delays = np.array(DELAYS_US)
    detunings = []
    for q in range(n):
        phases = np.unwrap(np.array([
            np.arctan2(ev[(d, "y", q)], ev[(d, "x", q)]) for d in DELAYS_US
        ]))
        slope = float(np.polyfit(delays, phases, 1)[0])  # rad/µs
        detunings.append(slope / (2 * np.pi) * 1000)     # kHz

    det = np.array(detunings)
    order = np.argsort(np.abs(det))
    print(f"\nCarte des détunings — {n} qubits, {args.shots} shots\n")
    print(f"  |détuning| médian : {np.median(np.abs(det)):.1f} kHz")
    print(f"  |détuning| moyen  : {np.abs(det).mean():.1f} kHz")
    for seuil in (10, 30, 60):
        print(f"  qubits > {seuil} kHz : {int((np.abs(det) > seuil).sum())}")
    print("\n  5 plus calmes :")
    for q in order[:5]:
        print(f"    q{q:3d} : {det[q]:+7.1f} kHz")
    print("  5 plus dériveurs :")
    for q in order[-5:]:
        print(f"    q{q:3d} : {det[q]:+7.1f} kHz")

    backend_name = getattr(backend, "name", str(backend))
    edges = [list(e) for e in backend.coupling_map.get_edges()] \
        if backend.coupling_map else []
    out = {
        "experiment": "detuning_map",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "delays_us": DELAYS_US,
        "num_qubits": n,
        "detunings_khz": detunings,
        "coupling_edges": edges,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"detuning_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
