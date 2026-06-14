"""Expérience 11 — GHZ record : chaîne composite + DD + mitigation readout.

Solution proposée au problème du choix de qubits pour l'intrication
profonde (RESEARCH.md, test 4) : chaîne sélectionnée par score composite
(tools/select_chain.py), dynamical decoupling XY4, et mitigation readout
calculée depuis 2 circuits de calibration exécutés DANS LE MÊME JOB.

Mitigation (erreurs readout indépendantes par qubit, mesurées in situ) :
  - parité X : exacte au 1er ordre — parité_vraie = parité_mesurée /
    prod_q(1 - p10_q - p01_q) (le terme croisé en (p01-p10) est ~1e-2 plus
    petit, négligé)
  - populations : P(0^n) corrigé par prod(1-p10_q), P(1^n) par
    prod(1-p01_q) (approximation : néglige les fuites entrantes, ~0.1 %)

Usage : python experiments/11_ghz_record.py --layout Q1,Q2,...
        [--target fake|ibm] [--backend NOM] [--sizes 20,22,24] [--dd]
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

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2 as Sampler

from src.backends import get_backend


def ghz_chain(n: int, x_basis: bool) -> QuantumCircuit:
    qc = QuantumCircuit(QuantumRegister(n, "q"), ClassicalRegister(n, "meas"))
    qc.h(0)
    for i in range(n - 1):
        qc.cx(i, i + 1)
    if x_basis:
        qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


def calib(n: int, ones: bool) -> QuantumCircuit:
    qc = QuantumCircuit(QuantumRegister(n, "q"), ClassicalRegister(n, "meas"))
    if ones:
        qc.x(range(n))
    qc.measure(range(n), range(n))
    return qc


def marginal_error(counts: dict[str, int], q: int, prepared: str) -> float:
    total = sum(counts.values())
    return sum(c for bits, c in counts.items()
               if bits[-(q + 1)] != prepared) / total


def populations(counts: dict[str, int], n: int) -> tuple[float, float]:
    total = sum(counts.values())
    return (counts.get("0" * n, 0) / total, counts.get("1" * n, 0) / total)


def x_parity(counts: dict[str, int]) -> float:
    total = sum(counts.values())
    return sum(((-1) ** bits.count("1")) * c for bits, c in counts.items()) / total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None)
    parser.add_argument("--layout", required=True,
                        help="chaîne physique (tools/select_chain.py)")
    parser.add_argument("--sizes", default="20,22,24")
    parser.add_argument("--dd", action="store_true")
    parser.add_argument("--shots", type=int, default=4096)
    args = parser.parse_args()

    chain = [int(x) for x in args.layout.split(",")]
    sizes = [int(x) for x in args.sizes.split(",")]
    nmax = max(sizes)
    if nmax > len(chain):
        sys.exit("--layout plus court que max(sizes)")

    backend = get_backend(args.target, args.backend)

    def transpiled(qc: QuantumCircuit):
        pm = generate_preset_pass_manager(
            optimization_level=1, backend=backend,
            initial_layout=chain[: qc.num_qubits])
        return pm.run(qc)

    circuits = [transpiled(calib(nmax, False)), transpiled(calib(nmax, True))]
    for n in sizes:
        circuits.append(transpiled(ghz_chain(n, x_basis=False)))
        circuits.append(transpiled(ghz_chain(n, x_basis=True)))

    sampler = Sampler(mode=backend)
    if args.dd:
        if args.target != "ibm":
            sys.exit("--dd n'a de sens que sur --target ibm")
        sampler.options.dynamical_decoupling.enable = True
        sampler.options.dynamical_decoupling.sequence_type = "XY4"
    job = sampler.run(circuits, shots=args.shots)
    result = job.result()

    counts0 = result[0].data.meas.get_counts()
    counts1 = result[1].data.meas.get_counts()
    p10 = [marginal_error(counts0, q, "0") for q in range(nmax)]
    p01 = [marginal_error(counts1, q, "1") for q in range(nmax)]

    dd_label = " + DD XY4" if args.dd else ""
    print(f"\nGHZ record — cible {args.target}{dd_label}, {args.shots} shots")
    print(f"Readout chaîne : p10 moyen {np.mean(p10):.4f}, "
          f"p01 moyen {np.mean(p01):.4f}\n")
    print("  N    F brute    F mitigée   (pop_mit, parité_mit)")
    rows = []
    best_gme = None
    for i, n in enumerate(sizes):
        cz = result[2 + 2 * i].data.meas.get_counts()
        cx = result[3 + 2 * i].data.meas.get_counts()
        pop0, pop1 = populations(cz, n)
        par = x_parity(cx)
        f_raw = (pop0 + pop1 + par) / 2

        a = np.prod([1 - p10[q] - p01[q] for q in range(n)])
        pop0_m = min(pop0 / np.prod([1 - p10[q] for q in range(n)]), 1.0)
        pop1_m = min(pop1 / np.prod([1 - p01[q] for q in range(n)]), 1.0)
        par_m = float(np.clip(par / a, -1.0, 1.0))
        f_mit = min((pop0_m + pop1_m + par_m) / 2, 1.0)

        rows.append({"n": n, "pop_raw": pop0 + pop1, "parity_raw": par,
                     "f_raw": f_raw, "pop_mit": pop0_m + pop1_m,
                     "parity_mit": par_m, "f_mit": f_mit})
        flag = "  <- GME" if f_mit > 0.5 else ""
        if f_mit > 0.5:
            best_gme = n
        print(f"  {n:2d}   {f_raw:.4f}     {f_mit:.4f}     "
              f"({pop0_m + pop1_m:.4f}, {par_m:+.4f}){flag}")

    if best_gme:
        print(f"\nPlus grand GHZ avec F mitigée > 0.5 : N = {best_gme}")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "ghz_record",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "layout": chain,
        "dynamical_decoupling": args.dd,
        "readout_p10": p10,
        "readout_p01": p01,
        "sizes": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"ghzrecord_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
