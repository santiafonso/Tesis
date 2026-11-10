"""Estado de la reconstrucción de los 13 g con el KMC corregido (`autoexp/kmc_ef/`, en Mendieta), sobre el continuo de
cada g: puntos medidos pintados con su SoC KMC (mismo colormap que el fondo), pseudo (cotas de corridas cortadas) con ×,
y la tanda en curso (`kmc.json["pending"]`) con círculos blancos.

Uso: python autoexp/kmc_ef_estado/plan.py <copia de autoexp/kmc_ef con g*/kmc.json>   -> plan.png
     (rsync -a --include='g*/' --include='kmc.json' --exclude='*' mendieta:Tesis-autoexp/autoexp/kmc_ef/ <copia>/)
"""
import json
import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from autoexp.oracle import load_truth

AQUI = os.path.dirname(os.path.abspath(__file__))
GS = [-8, -7, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4]


def coords(rc, res=128):
    """(row, col) de la grilla 128 -> (log l, log Xi); row 0 = log Xi 2, col 0 = log l -4."""
    rc = np.asarray(rc, dtype=float).reshape(-1, 2)
    return -4 + rc[:, 1] * 6 / (res - 1), 2 - rc[:, 0] * 6 / (res - 1)


def main():
    src = sys.argv[1]
    fig, axs = plt.subplots(3, 5, figsize=(20, 12), constrained_layout=True)
    for ax in axs.flat[len(GS):]:
        ax.axis("off")
    tot = 0
    for ax, g in zip(axs.flat, GS):
        try:
            ax.imshow(load_truth(float(g)), cmap="viridis", vmin=0, vmax=1, extent=[-4, 2, -4, 2], aspect="auto",
                      alpha=0.45)
        except FileNotFoundError:  # sin el continuo de ese g queda el fondo vacío
            pass
        ax.set_xlim(-4, 2)
        ax.set_ylim(-4, 2)
        st = json.load(open(os.path.join(src, "g%d" % g, "kmc.json")))
        pseudo = {"%d,%d" % tuple(p) for p in st.get("pseudo", [])}
        med = [(tuple(map(int, k.split(","))), v) for k, v in st.get("known", {}).items() if k not in pseudo]
        if med:
            x, y = coords([m[0] for m in med])
            ax.scatter(x, y, s=34, c=[m[1] for m in med], cmap="viridis", vmin=0, vmax=1, edgecolors="k",
                       linewidths=0.6, zorder=3)
        if pseudo:
            x, y = coords([tuple(map(int, p.split(","))) for p in pseudo])
            ax.scatter(x, y, s=30, marker="x", c="r", linewidths=1.2, zorder=3)
        pend = st.get("pending", [])
        if pend:
            x, y = coords(pend)
            ax.scatter(x, y, s=60, facecolors="none", edgecolors="w", linewidths=1.6, zorder=4)
        n = len(st.get("known", {}))
        tot += n
        espera = "esperando contenedor" if n == 0 else "tanda %d corriendo" % len(st.get("rounds", []))
        ax.set_title("g = %+d: %d / %d  (%s)" % (g, n, st.get("budget", 96), espera), fontsize=11,
                     color="0.5" if n == 0 else "k")
        ax.set_xlabel("log ℓ")
        ax.set_ylabel("log Ξ")
    sm = plt.cm.ScalarMappable(cmap="viridis", norm=plt.Normalize(0, 1))
    fig.colorbar(sm, ax=axs, shrink=0.5, label="SoC máx (fondo: continuo; puntos: KMC corregido)")
    leg = axs.flat[-1]
    leg.scatter([], [], s=34, c="0.6", edgecolors="k", label="medido (color = SoC KMC)")
    leg.scatter([], [], s=30, marker="x", c="r", label="pseudo (cota, corrida cortada)")
    leg.scatter([], [], s=60, facecolors="none", edgecolors="0.3", linewidths=1.6, label="tanda en curso")
    leg.legend(loc="center", fontsize=12, frameon=False)
    fig.suptitle("Reconstrucción con KMC corregido, 13 g: %d / %d puntos (estado al %s)"
                 % (tot, 96 * len(GS), time.strftime("%d/%m %H:%M")), fontsize=15)
    out = os.path.join(AQUI, "plan.png")
    fig.savefig(out, dpi=110)
    print(out)


if __name__ == "__main__":
    main()
