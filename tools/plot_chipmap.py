"""Heatmap de la cartographie readout (exp. 07) — analyse locale, 0 s de QPU.

Lit le JSON chipmap_*.json le plus récent de results/ (ou le chemin donné)
et produit deux figures dans results/ :
  - heatmap en grille (échelle log) avec les pires qubits annotés
  - histogramme de la distribution des erreurs

Usage : python tools/plot_chipmap.py [chemin/vers/chipmap.json]
"""

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        candidates = sorted((ROOT / "results").glob("chipmap_*.json"))
        if not candidates:
            sys.exit("Aucun chipmap_*.json dans results/ — lance l'exp. 07.")
        path = candidates[-1]
    data = json.loads(path.read_text())

    n = data["num_qubits"]
    avgs = np.array([r["avg"] for r in data["qubits"]])
    backend = data["backend"]
    stamp = data["timestamp"][:16]

    # Grille la plus carrée possible (le vrai layout est heavy-hex, mais la
    # grille suffit pour repérer les outliers).
    cols = math.ceil(math.sqrt(n))
    lines = math.ceil(n / cols)
    grid = np.full(lines * cols, np.nan)
    grid[:n] = np.clip(avgs, 1e-4, None)
    grid = grid.reshape(lines, cols)

    fig, ax = plt.subplots(figsize=(11, 8))
    im = ax.imshow(grid, norm=LogNorm(vmin=1e-3, vmax=0.5), cmap="inferno_r")
    for q in range(n):
        if avgs[q] > 0.05:
            ax.annotate(f"q{q}", (q % cols, q // cols), ha="center",
                        va="center", fontsize=7, color="white")
    ax.set_title(f"Erreur readout moyenne par qubit — {backend} ({stamp} UTC)\n"
                 f"médiane {100 * np.median(avgs):.2f} % | "
                 f"qubits > 5 % : {(avgs > 0.05).sum()}")
    ax.set_xticks([])
    ax.set_yticks([])
    fig.colorbar(im, label="erreur moyenne (log)")
    out1 = ROOT / "results" / (path.stem + "_heatmap.png")
    fig.savefig(out1, dpi=150, bbox_inches="tight")

    fig2, ax2 = plt.subplots(figsize=(8, 5))
    ax2.hist(100 * avgs, bins=np.logspace(np.log10(0.05), np.log10(60), 40))
    ax2.set_xscale("log")
    ax2.set_xlabel("erreur readout moyenne (%)")
    ax2.set_ylabel("nombre de qubits")
    ax2.set_title(f"Distribution des erreurs readout — {backend}")
    ax2.axvline(100 * np.median(avgs), color="red", linestyle="--",
                label=f"médiane {100 * np.median(avgs):.2f} %")
    ax2.legend()
    out2 = ROOT / "results" / (path.stem + "_hist.png")
    fig2.savefig(out2, dpi=150, bbox_inches="tight")

    print(f"Figures écrites :\n  {out1.relative_to(ROOT)}\n  {out2.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
