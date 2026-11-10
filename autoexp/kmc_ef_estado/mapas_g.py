"""Continuo | KMC (final TPS+DIP) con los puntos simulados | KMC − continuo, por g (pedido del usuario 2/11).

Puntos KMC sobre el mapa KMC: medidos (blanco), pseudo = cortados a 8 h, valor por monotonía (x roja), control =
puntos no usados para reconstruir, solo para medir el error (triángulo naranja).

Uso: python autoexp/kmc_ef_estado/mapas_g.py <copia de kmc_ef> g [g ...]
     La copia necesita, por g, kmc.json, dip/final.npy y control.csv (+ control.json para el RMS del control).
     -> autoexp/kmc_ef_estado/mapas_g<g1>_g<g2>...png (13 g -> mapas_todos.png)
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp import kmc_planner as P  # noqa: E402
from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
EXT = (-4, 2, -4, 2)
PER_ROW = 2  # g por fila (3 paneles cada uno)


def puntos(gd):
    st = P.load(os.path.join(gd, "kmc.json"))
    ps = P.st_pseudo(st)
    med = np.array([P.to_log(st, *k) for k in st["known_d"] if k not in ps]).reshape(-1, 2)
    pse = np.array([P.to_log(st, *k) for k in st["known_d"] if k in ps]).reshape(-1, 2)
    cp = os.path.join(gd, "control.csv")
    ctl = np.loadtxt(cp, delimiter=",", skiprows=1, usecols=(2, 3), ndmin=2) if os.path.exists(cp) else np.zeros((0, 2))
    return med, pse, ctl


def main():
    kmc, gs = sys.argv[1], [float(x) for x in sys.argv[2:]]
    per = 1 if len(gs) <= 3 else PER_ROW
    nrow = -(-len(gs) // per)
    fig, axs = plt.subplots(nrow, 3 * per, figsize=(6.2 * 3 * per, 5.2 * nrow + 1.2), squeeze=False)
    for a in axs.flat:
        a.axis("off")
    for k, g in enumerate(gs):
        gd = os.path.join(kmc, "g%d" % g)
        con = load_truth("%.1f" % g)
        fin = np.load(os.path.join(gd, "dip", "final.npy"))
        dif = fin - con
        med, pse, ctl = puntos(gd)
        cj = os.path.join(gd, "control.json")
        c = json.load(open(cj)).get("fusion", {}) if os.path.exists(cj) else {}
        row, c0 = k // per, 3 * (k % per)
        tit = ("continuo", "KMC: %d medidos, %d pseudo%s" % (len(med), len(pse),
               " · control %.3f" % c["rms"] if c else ""), "KMC − continuo (RMS %.3f)" % np.sqrt(np.mean(dif ** 2)))
        for j, (img, cm, lim) in enumerate(((con, "viridis", (0, 1)), (fin, "viridis", (0, 1)), (dif, "RdBu_r", (-0.5, 0.5)))):
            ax = axs[row, c0 + j]
            ax.axis("on")
            im = ax.imshow(img, extent=EXT, cmap=cm, vmin=lim[0], vmax=lim[1], aspect="auto")
            ax.set_title("g = %+d · %s" % (g, tit[j]), fontsize=10.5, fontweight="bold" if j == 0 else None)
            ax.set_xlabel(r"log $\ell$")
            ax.set_ylabel(r"log $\Xi$")
            plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03).set_label("SoC máx" if cm == "viridis" else "Δ SoC")
            if j == 1:
                ax.scatter(med[:, 1], med[:, 0], s=13, c="w", edgecolor="k", lw=0.5, label="medido")
                ax.scatter(pse[:, 1], pse[:, 0], s=26, marker="x", c="r", lw=1.3, label="pseudo (cota)")
                ax.scatter(ctl[:, 1], ctl[:, 0], s=26, marker="^", c="#ff9f1c", edgecolor="k", lw=0.5, label="control")
            if j == 2:
                ax.scatter(ctl[:, 1], ctl[:, 0], s=20, marker="^", c="#ff9f1c", edgecolor="k", lw=0.5)
    h, lab = axs[0, 1].get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", ncol=3, fontsize=12, bbox_to_anchor=(0.5, 0.985), markerscale=1.6)
    fig.suptitle("Reconstrucción con KMC corregido: continuo | KMC con sus puntos simulados | diferencia", fontsize=16, y=0.998)
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    name = "todos" if len(gs) == 13 else "_".join("g%d" % g for g in gs)
    out = os.path.join(AQUI, "mapas_%s.png" % name)
    fig.savefig(out, dpi=110)
    print(out)


if __name__ == "__main__":
    main()
