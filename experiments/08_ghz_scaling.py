"""Expérience 08 — Passage à l'échelle de l'intrication : états GHZ.

On prépare des états GHZ (|00...0> + |11...1>)/sqrt(2) de taille croissante
et on estime leur fidélité avec deux mesures par taille :
  - base Z : populations P(00...0) + P(11...1)
  - base X : parité <X^(x)N> (= 1 pour un GHZ parfait, quel que soit N)
Estimation F ~ (populations + parité)/2 — approximation standard (la parité
X inclut des cohérences d'ordre inférieur ; la mesure exacte demanderait un
scan complet de parité). F > 0.5 est le seuil témoin d'intrication
multipartite véritable.

Le layout est laissé au transpileur (optimization_level=2), qui choisit
les qubits selon les données de calibration de la machine.

Usage : python experiments/08_ghz_scaling.py [--target fake|ibm]
        [--backend NOM] [--shots N] [--sizes 2,3,4,...]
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

DEFAULT_SIZES = [2, 3, 4, 5, 6, 8, 10, 12, 15]


def ghz_circuit(n: int, x_basis: bool, topology: str = "chain") -> QuantumCircuit:
    qc = QuantumCircuit(n)
    qc.h(0)
    if topology == "chain":
        # Profondeur N-1 : les premiers qubits attendent longtemps.
        for i in range(n - 1):
            qc.cx(i, i + 1)
    else:
        # Arbre de fan-out : profondeur ceil(log2 N), mais le routage sur
        # la topologie heavy-hex insérera des SWAP (plus de portes 2q).
        filled = 1
        while filled < n:
            for src in range(min(filled, n - filled)):
                qc.cx(src, filled + src)
            filled *= 2
    if x_basis:
        qc.h(range(n))
    qc.measure_all()
    return qc


def populations(counts: dict[str, int], n: int) -> float:
    total = sum(counts.values())
    return (counts.get("0" * n, 0) + counts.get("1" * n, 0)) / total


def x_parity(counts: dict[str, int]) -> float:
    total = sum(counts.values())
    return sum(((-1) ** bits.count("1")) * c for bits, c in counts.items()) / total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--shots", type=int, default=4096)
    parser.add_argument("--sizes", default=None,
                        help="tailles GHZ, ex: 2,3,5,10")
    parser.add_argument("--topology", default="chain", choices=["chain", "tree"],
                        help="chain = profondeur N-1 ; tree = profondeur log2(N)")
    parser.add_argument("--dd", action="store_true",
                        help="active le dynamical decoupling XY4 (cible ibm)")
    parser.add_argument("--layout", default=None,
                        help="chaîne physique explicite (qubits connectés dans "
                             "l'ordre, cf. tools/find_chains.py) — topologie "
                             "chain uniquement")
    args = parser.parse_args()

    sizes = ([int(x) for x in args.sizes.split(",")] if args.sizes
             else DEFAULT_SIZES)

    circuits = []
    for n in sizes:
        circuits.append(ghz_circuit(n, x_basis=False, topology=args.topology))
        circuits.append(ghz_circuit(n, x_basis=True, topology=args.topology))

    backend = get_backend(args.target, args.backend)
    if args.layout:
        chain = [int(x) for x in args.layout.split(",")]
        if args.topology != "chain" or max(sizes) > len(chain):
            sys.exit("--layout : topologie chain et chaîne >= max(sizes) requis")
        # Layout figé, optimization_level=1 : les CX suivent les arêtes
        # physiques de la chaîne, aucun SWAP inséré.
        isa = []
        for qc in circuits:
            pm = generate_preset_pass_manager(
                optimization_level=1, backend=backend,
                initial_layout=chain[: qc.num_qubits],
            )
            isa.append(pm.run(qc))
    else:
        pm = generate_preset_pass_manager(optimization_level=2, backend=backend)
        isa = pm.run(circuits)

    sampler = Sampler(mode=backend)
    if args.dd:
        if args.target != "ibm":
            sys.exit("--dd n'a de sens que sur --target ibm")
        sampler.options.dynamical_decoupling.enable = True
        sampler.options.dynamical_decoupling.sequence_type = "XY4"
    job = sampler.run(isa, shots=args.shots)
    result = job.result()

    dd_label = " + DD XY4" if args.dd else ""
    print(f"\nGHZ scaling — cible {args.target}, topologie {args.topology}"
          f"{dd_label}, {args.shots} shots\n")
    print("  N    populations   parité X    F estimée")
    rows = []
    max_gme = None
    for i, n in enumerate(sizes):
        counts_z = result[2 * i].data.meas.get_counts()
        counts_x = result[2 * i + 1].data.meas.get_counts()
        pop = populations(counts_z, n)
        par = x_parity(counts_x)
        fid = (pop + par) / 2
        rows.append({"n": n, "populations": pop, "x_parity": par,
                     "fidelity_est": fid})
        flag = "  <- F > 0.5 : intrication GME" if fid > 0.5 else ""
        if fid > 0.5:
            max_gme = n
        print(f"  {n:2d}     {pop:.4f}       {par:+.4f}     {fid:.4f}{flag}")

    if max_gme:
        print(f"\nPlus grand GHZ avec F estimée > 0.5 : N = {max_gme}")
    print("(approximation : la parité X surestime légèrement la cohérence)")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "ghz_scaling",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "topology": args.topology,
        "dynamical_decoupling": args.dd,
        "layout": args.layout,
        "sizes": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    suffix = f"_{args.topology}" + ("_dd" if args.dd else "")
    path = results_dir / f"ghz_{args.target}{suffix}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
