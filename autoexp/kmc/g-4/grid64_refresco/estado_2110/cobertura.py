"""Qué puntos se simularon en el crudo corregido vs el viejo (g=-4, 64x64). Viejo:
`grid64/final_lector/{mapa_corregido,cota}.npy` (cota = cortada a las 24 h, el valor es un mínimo).
Corregido: `mapa.npy` de `crudo.py`.

Uso: python autoexp/kmc/g-4/grid64_refresco/estado_2110/cobertura.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

AQUI = os.path.dirname(os.path.abspath(__file__))
VIEJO = os.path.join(AQUI, "..", "..", "grid64", "final_lector")
RES = 64
lx = np.linspace(2, -4, RES)
le = np.linspace(-4, 2, RES)


def main():
    old = np.load(os.path.join(VIEJO, "mapa_corregido.npy"))
    cota = np.load(os.path.join(VIEJO, "cota.npy"))
    new = np.load(os.path.join(AQUI, "mapa.npy"))
    hay = np.isfinite(new)

    d = 6 / 63 / 2
    ext = [le[0] - d, le[-1] + d, lx[-1] - d, lx[0] + d]
    kw = dict(extent=ext, aspect="auto", interpolation="nearest")
    cm = plt.get_cmap("viridis").copy()
    cm.set_bad("0.8")
    fig, axs = plt.subplots(1, 3, figsize=(20, 5.8), constrained_layout=True)

    im = axs[0].imshow(old, cmap=cm, vmin=0, vmax=1, **kw)
    axs[0].contourf(le, lx, cota.astype(float), levels=[0.5, 1.5], colors="none", hatches=["///"])
    axs[0].contour(le, lx, cota.astype(float), levels=[0.5], colors="k", linewidths=1.2)
    axs[0].legend([Patch(facecolor="none", edgecolor="k", hatch="///")],
                  ["cortadas a las 24 h (%d, valor mínimo)" % cota.sum()], loc="lower right", fontsize=9)
    axs[0].set_title("KMC viejo (binario con errores): %d puntos" % np.isfinite(old).sum())
    fig.colorbar(im, ax=axs[0], label="SoC máx")

    im = axs[1].imshow(np.ma.masked_invalid(new), cmap=cm, vmin=0, vmax=1, **kw)
    axs[1].legend([Patch(facecolor="0.8")], ["no simulado (log ℓ < −2.5)"], loc="lower right", fontsize=9)
    axs[1].set_title("KMC corregido: %d puntos" % hay.sum())
    fig.colorbar(im, ax=axs[1], label="SoC máx")

    # 0 = los dos terminados, 1 = solo viejo (terminado), 2 = solo viejo (cota), 3 = solo corregido
    cat = np.where(hay, 0, np.where(cota, 2, 1)).astype(float)
    cat[hay & ~np.isfinite(old)] = 3
    cols = ["#1b9e77", "#7570b3", "#d95f02", "#e7298a"]
    axs[2].imshow(cat, cmap=ListedColormap(cols), vmin=-0.5, vmax=3.5, **kw)
    n = [(cat == k).sum() for k in range(4)]
    etiquetas = ["viejo y corregido (%d)" % n[0], "solo viejo, terminado (%d)" % n[1],
                 "solo viejo, cortado a 24 h (%d)" % n[2], "solo corregido (%d)" % n[3]]
    axs[2].legend([Patch(facecolor=c) for c, k in zip(cols, n) if k],
                  [e for e, k in zip(etiquetas, n) if k], loc="lower right", fontsize=9)
    axs[2].set_title("Qué se simuló en cada uno")

    for ax in axs:
        ax.set_xlabel("log ℓ")
        ax.set_ylabel("log Ξ")
        ax.axvline(-2.5, color="w", lw=1, ls="--")
    fig.suptitle("g = −4, crudo 64×64: viejo vs corregido (1 réplica por punto)", fontsize=14)
    out = os.path.join(AQUI, "cobertura.png")
    fig.savefig(out, dpi=130)
    print(n, "->", out)


if __name__ == "__main__":
    main()
