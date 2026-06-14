"""Expérience 09 — Spectroscopie Ramsey : détuning et couplage ZZ résiduel.

Question de recherche : la phase cohérente parasite identifiée dans les
grands GHZ (parité négative, supprimée par DD) vient-elle :
  (a) d'un couplage ZZ résiduel entre qubits voisins (dépend de l'état du
      voisin), ou
  (b) d'un détuning quasi-statique individuel (dérive de fréquence du
      qubit, indépendante du voisin) ?

Méthode : interférométrie Ramsey. On met le qubit cible en superposition
(sx), on attend t, et on lit sa phase phi(t) = atan2(<Y>, <X>). On répète
avec le voisin préparé en |0> puis en |1> :
  - pente de phi(t) avec voisin |0>            -> détuning propre (b)
  - DIFFÉRENCE des pentes voisin |1> vs |0>    -> couplage ZZ (a)

Sur les Heron (coupleurs accordables), le ZZ résiduel est censé être
fortement supprimé — c'est précisément ce qu'on vérifie. Les paires
mesurées sont des arêtes physiques réelles du coupling map, choisies
disjointes pour être mesurées en parallèle.

Usage : python experiments/09_zz_crosstalk.py [--target fake|ibm]
        [--backend NOM] [--npairs 3] [--shots N]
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
PREFERRED = [6, 12, 54, 87, 134]  # meilleurs qubits readout (exp. 07)


def pick_disjoint_pairs(backend, npairs: int) -> list[tuple[int, int]]:
    """Arêtes du coupling map, en privilégiant les meilleurs qubits,
    mutuellement disjointes (mesure en parallèle sans recouvrement)."""
    edges = list(backend.coupling_map.get_edges())
    edges.sort(key=lambda e: min(
        PREFERRED.index(q) if q in PREFERRED else 99 for q in e))
    chosen, used = [], set()
    for a, b in edges:
        if a not in used and b not in used:
            chosen.append((a, b))
            used.update((a, b))
        if len(chosen) == npairs:
            break
    return chosen


def ramsey_circuit(npairs: int, control_one: bool, delay_us: float,
                   basis: str) -> QuantumCircuit:
    """Logique : qubit 2k = cible, 2k+1 = contrôle. Mesure les cibles."""
    qq = QuantumRegister(2 * npairs, "q")
    cc = ClassicalRegister(npairs, "meas")
    qc = QuantumCircuit(qq, cc)
    for k in range(npairs):
        t, c = 2 * k, 2 * k + 1
        qc.sx(t)
        if control_one:
            qc.x(c)
        qc.delay(delay_us, t, unit="us")
        qc.delay(delay_us, c, unit="us")
        if basis == "x":
            qc.h(t)
        else:  # y
            qc.sdg(t)
            qc.h(t)
        qc.measure(t, k)
    return qc


def expval(counts: dict[str, int], k: int) -> float:
    """<X> ou <Y> : +1 pour bit 0, -1 pour bit 1, marginal sur la cible k."""
    total = sum(counts.values())
    plus = sum(n for bits, n in counts.items() if bits[-(k + 1)] == "0")
    return 2 * plus / total - 1


def phase_slope(phases: np.ndarray, delays: np.ndarray) -> float:
    """Pente dphi/dt (rad/µs) après déroulement des sauts de 2pi."""
    unwrapped = np.unwrap(phases)
    return float(np.polyfit(delays, unwrapped, 1)[0])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default="fake", choices=["ideal", "fake", "ibm"])
    parser.add_argument("--backend", default=None,
                        help="fige le QPU (ex: ibm_marrakesh) au lieu de least_busy")
    parser.add_argument("--npairs", type=int, default=3)
    parser.add_argument("--shots", type=int, default=1024)
    args = parser.parse_args()

    backend = get_backend(args.target, args.backend)
    pairs = pick_disjoint_pairs(backend, args.npairs)
    npairs = len(pairs)
    layout = [q for pair in pairs for q in pair]  # [t1,c1,t2,c2,...]
    print(f"Paires (cible, contrôle) : {pairs}")

    circuits, meta = [], []
    for control_one in (False, True):
        for d in DELAYS_US:
            for basis in ("x", "y"):
                circuits.append(ramsey_circuit(npairs, control_one, d, basis))
                meta.append((control_one, d, basis))

    pm = generate_preset_pass_manager(
        optimization_level=1, backend=backend,
        initial_layout=layout, scheduling_method="asap",
    )
    isa = pm.run(circuits)

    sampler = Sampler(mode=backend)
    job = sampler.run(isa, shots=args.shots)
    result = job.result()

    # exp[control][basis][delay][pair] -> valeur
    ev: dict = {}
    for i, (c1, d, basis) in enumerate(meta):
        counts = result[i].data.meas.get_counts()
        for k in range(npairs):
            ev[(c1, d, basis, k)] = expval(counts, k)

    delays = np.array(DELAYS_US)
    print(f"\nRamsey ZZ — cible {args.target}, {args.shots} shots, "
          f"délais {DELAYS_US} µs\n")
    print("  paire (T,C)     détuning T (kHz)   ZZ (kHz)")
    rows = []
    for k, (t, c) in enumerate(pairs):
        slopes = {}
        for c1 in (False, True):
            phases = np.array([
                np.arctan2(ev[(c1, d, "y", k)], ev[(c1, d, "x", k)])
                for d in DELAYS_US
            ])
            slopes[c1] = phase_slope(phases, delays)
        # rad/µs -> kHz : /(2pi) donne MHz, x1000 donne kHz
        detuning_khz = slopes[False] / (2 * np.pi) * 1000
        zz_khz = (slopes[True] - slopes[False]) / (2 * np.pi) * 1000
        rows.append({"target": t, "control": c,
                     "detuning_khz": detuning_khz, "zz_khz": zz_khz,
                     "slope_c0_rad_per_us": slopes[False],
                     "slope_c1_rad_per_us": slopes[True]})
        print(f"  ({t:3d},{c:3d})      {detuning_khz:+10.2f}      "
              f"{zz_khz:+8.2f}")

    print("\nLecture : |ZZ| >> |détuning| -> la phase parasite des GHZ vient")
    print("du voisin (a) ; |détuning| >> |ZZ| -> dérive individuelle (b).")

    backend_name = getattr(backend, "name", str(backend))
    out = {
        "experiment": "ramsey_zz_crosstalk",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target,
        "backend": backend_name if isinstance(backend_name, str) else backend_name(),
        "shots": args.shots,
        "delays_us": DELAYS_US,
        "pairs": rows,
    }
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = results_dir / f"zz_{args.target}_{stamp}.json"
    path.write_text(json.dumps(out, indent=2))
    print(f"\nRésultats sauvés : {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
