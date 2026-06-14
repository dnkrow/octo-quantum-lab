"""Figure de synthèse GHZ : F estimée vs N pour toutes les conditions
mesurées (chaîne, arbre, chaîne+DD) — analyse locale, 0 s de QPU.

Agrège tous les ghz_ibm*.json de results/ et trace une courbe par
condition (topologie, DD). Sortie : results/ghz_scaling.png

Usage : python tools/plot_ghz.py
"""

import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]

LABELS = {
    ("chain", False): ("chaîne", "tab:blue", "o"),
    ("tree", False): ("arbre log-depth", "tab:orange", "s"),
    ("chain", True): ("chaîne + DD XY4", "tab:green", "^"),
}


def main() -> None:
    series = defaultdict(dict)  # (topology, dd) -> {n: fid}
    for path in sorted((ROOT / "results").glob("ghz_ibm*.json")):
        data = json.loads(path.read_text())
        key = (data.get("topology", "chain"),
               data.get("dynamical_decoupling", False))
        for row in data["sizes"]:
            # En cas de doublon (N=15 mesuré 2x), garder le plus récent.
            series[key][row["n"]] = row["fidelity_est"]

    fig, ax = plt.subplots(figsize=(9, 6))
    for key, points in sorted(series.items()):
        label, color, marker = LABELS.get(key, (str(key), "gray", "x"))
        ns = sorted(points)
        ax.plot(ns, [points[n] for n in ns], marker=marker, color=color,
                label=label)
    ax.axhline(0.5, color="red", linestyle="--",
               label="seuil GME (F = 0.5)")
    ax.axhline(0, color="gray", linewidth=0.5)
    ax.set_xlabel("N qubits")
    ax.set_ylabel("fidélité GHZ estimée (populations + parité X)/2")
    ax.set_title("Intrication GHZ vs taille — ibm_marrakesh (2026-06-11)")
    ax.legend()
    ax.grid(alpha=0.3)
    out = ROOT / "results" / "ghz_scaling.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Figure écrite : {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
