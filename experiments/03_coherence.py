"""Expérience 03 — Temps de cohérence T1 et T2 (echo de Hahn).

T1 (relaxation) : on prépare |1> (porte X), on attend un délai t, on mesure.
  P(1) décroît en A·exp(-t/T1) + B. C'est le temps que met le qubit excité
  à retomber vers |0> — la cause physique de l'asymétrie readout P(0|1)
  observée dans l'expérience 02.

T2 (déphasage, séquence echo) : sx — t/2 — x — t/2 — sx. Les trois portes
  composent l'identité, donc sans bruit on retrouve |0>. Le x central
  refocalise le déphasage lent (echo de Hahn). P(0) décroît en
  A·exp(-t/T2) + 0.5.

Chaque délai = 1 circuit ; les 5 qubits sont mesurés en parallèle puis
marginalisés. Fit exponentiel par qubit via scipy.

Usage : python experiments/03_coherence.py [--target fake|ibm]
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
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend

DELAYS_US = [1, 25, 50, 75, 100, 150, 200, 300, 400]


def _empty(n: int) -> QuantumCircuit:
    # Registre classique nommé "meas" (comme measure_all) mais SANS la
    # barrière, que ConstrainedReschedule ne sait pas traiter.
    return QuantumCircuit(QuantumRegister(n, "q"), ClassicalRegister(n, "meas"))


def t1_circuit(n: int, delay_us: float) -> QuantumCircuit:
    qc = _empty(n)
    qc.x(range(n))
    qc.delay(delay_us, range(n), unit="us")
    qc.measure(range(n), range(n))
    return qc


def t2_echo_circuit(n: int, delay_us: float) -> QuantumCircuit:
    qc = _empty(n)
    qc.sx(range(n))
    qc.delay(delay_us / 2, range(n), unit="us")
    qc.x(range(n))
    qc.delay(delay_us / 2, range(n), unit="us")
    qc.sx(range(n))
    qc.measure(range(n), range(n))
    return qc


def marginal_prob(counts: dict[str, int], qubit: int, value: str) -> float:
    total = sum(counts.values())
    hits = sum(n for bits, n in counts.items() if bits[-(qubit + 1)] == value)
    return hits / total


def decay(t, amp, tau, offset):
    return amp * np.exp(-t / tau) + offset


def fit_tau(delays: list[float], probs: list[float], offset0: float) -> float | None:
    """Fit A·exp(-t/tau)+B ; retourne tau en µs, ou None si le fit échoue."""
    try:
        popt, _ = curve_fit(
            decay,
            np.array(delays),
            np.array(probs),
            p0=[max(probs) - offset0, 150.0, offset0],
            bounds=([0.0, 1.0, 0.0], [1.0, 5000.0, 1.0]),
            maxfev=10000,
        )
        return float(popt[1])
    except (RuntimeError, ValueError):
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--qubits", type=int, default=5)
    parser.add_argument("--layout", default=None,
                        help="qubits physiques à mesurer, ex: 6,12,87,54,134")
    parser.add_argument("--shots", type=int, default=2048)
    args = parser.parse_args()

    layout = ([int(x) for x in args.layout.split(",")] if args.layout
              else list(range(args.qubits)))
    n = len(layout)
    circuits = [t1_circuit(n, d) for d in DELAYS_US]
    circuits += [t2_echo_circuit(n, d) for d in DELAYS_US]

    backend = get_backend(args.target, args.backend)
    # scheduling_method requis : les délais doivent être alignés sur la
    # granularité temporelle du backend (ConstrainedReschedule).
    pm = generate_preset_pass_manager(
        optimization_level=1,
        backend=backend,
        initial_layout=layout,
        scheduling_method="asap",
    )
    isa_circuits = pm.run(circuits)

    sampler = Sampler(mode=backend)
    job = sampler.run(isa_circuits, shots=args.shots)
    result = job.result()

    nd = len(DELAYS_US)
    t1_counts = [result[i].data.meas.get_counts() for i in range(nd)]
    t2_counts = [result[nd + i].data.meas.get_counts() for i in range(nd)]

    print(f"\nCohérence — cible {args.target}, {n} qubits, "
          f"{args.shots} shots, délais {DELAYS_US} µs\n")
    print("  qubit   T1 (µs)    T2 echo (µs)   T2/T1")
    rows = []
    for q in range(n):
        phys = layout[q]
        p1 = [marginal_prob(c, q, "1") for c in t1_counts]
        p0 = [marginal_prob(c, q, "0") for c in t2_counts]
        t1 = fit_tau(DELAYS_US, p1, offset0=0.0)
        t2 = fit_tau(DELAYS_US, p0, offset0=0.5)
        ratio = (t2 / t1) if (t1 and t2) else None
        rows.append({
            "qubit": phys, "t1_us": t1, "t2_echo_us": t2,
            "p1_vs_delay": p1, "p0_echo_vs_delay": p0,
        })
        t1_s = f"{t1:8.1f}" if t1 else "  (fit KO)"
        t2_s = f"{t2:8.1f}" if t2 else "  (fit KO)"
        r_s = f"{ratio:5.2f}" if ratio else "    —"
        print(f"  {phys:5d}  {t1_s}     {t2_s}      {r_s}")

    fitted = [r for r in rows if r["t1_us"]]
    if fitted:
        med = sorted(r["t1_us"] for r in fitted)[len(fitted) // 2]
        print(f"\nT1 médian : {med:.0f} µs "
              f"(limite physique : T2 <= 2·T1)")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "coherence_t1_t2echo",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "delays_us": DELAYS_US,
        "qubits": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"coherence_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
