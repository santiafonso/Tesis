"""Estado de la reconstrucción de los 13 g con el KMC corregido (`autoexp/kmc_ef/`, en Mendieta): puntos medidos
(`kmc.json["known"]`) y la tanda pedida que espera en cola, sobre el continuo de cada g.

Uso: python autoexp/kmc_ef_estado/plan.py <copia de autoexp/kmc_ef con g*/kmc.json y tanda_*.csv>
"""
import csv
import glob
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
GS = [-8, -7, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4]


def main():
    src = sys.argv[1]
    fig, axs = plt.subplots(3, 5, figsize=(20, 12), constrained_layout=True)
    for ax in axs.flat[len(GS):]:
        ax.axis("off")
    for ax, g in zip(axs.flat, GS):
        f = "results/phase_diagram_g/g%.1f/soc.npy" % g
        if os.path.exists(f):  # sin el continuo de ese g queda el fondo vacío
            im = ax.imshow(np.load(f), cmap="viridis", vmin=0, vmax=1, extent=[-4, 2, -4, 2], aspect="auto", alpha=0.55,
                           origin="lower")  # soc.npy: fila 0 = log Xi -4
        ax.set_xlim(-4, 2)
        ax.set_ylim(-4, 2)
        st = json.load(open(os.path.join(src, "g%d" % g, "kmc.json")))
        known = st.get("known", [])
        pend = []
        for f in sorted(glob.glob(os.path.join(src, "g%d" % g, "tanda_*.csv"))):
            pend += [(float(r["logxi"]), float(r["logell"])) for r in csv.DictReader(open(f))]
        if pend:
            y, x = np.array(pend).T
            ax.scatter(x, y, s=22, facecolors="none", edgecolors="w", linewidths=1.2)
        ax.set_title("g = %+d: %d / %d medidos, %d en cola" % (g, len(known), st.get("budget", 96), len(pend)),
                     fontsize=11)
        ax.set_xlabel("log ℓ")
        ax.set_ylabel("log Ξ")
    fig.colorbar(im, ax=axs, shrink=0.5, label="SoC máx del continuo (fondo)")
    fig.suptitle("Reconstrucción con KMC corregido, 13 g (estado al 21/10): círculos blancos = tanda 1 pedida, "
                 "esperando los contenedores 433757-60", fontsize=14)
    out = os.path.join(AQUI, "plan.png")
    fig.savefig(out, dpi=110)
    print(out)


if __name__ == "__main__":
    main()
