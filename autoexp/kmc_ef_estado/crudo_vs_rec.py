"""g=-4: crudo 64x64 (KMC punto por punto) | reconstrucción con 96 puntos (TPS+DIP, 128x128) | reconstrucción − crudo.
La diferencia se toma en la grilla del crudo (la reconstrucción en el píxel de 128 más cercano a cada punto del crudo), solo
donde el crudo terminó. Para mostrar que la reconstrucción es fiel (pedido de los profes 2/11: crudos + reconstruido).

Uso: python autoexp/kmc_ef_estado/crudo_vs_rec.py <copia de kmc_ef> <copia liviana de las tandas> [log l mínimo]
     (con el mínimo, p. ej. -3 = corte del 2/11, se recorta el eje y las métricas)
     -> autoexp/kmc_ef_estado/crudo_vs_rec.png (crudo_vs_rec_l<mín>.png)
"""
import csv
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from autoexp import kmc_planner as P  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
VIEJO = os.path.join(AQUI, "..", "kmc", "g-4", "grid64_refresco", "estado_2110", "mapa.npy")
EXT = (-4, 2, -4, 2)
RES = 64


def main():
    kmc, liv = sys.argv[1], sys.argv[2]
    lmin = float(sys.argv[3]) if len(sys.argv) > 3 else -4.0
    m = np.load(VIEJO)
    pend = np.zeros((RES, RES), bool)
    for p in glob.glob(os.path.join(liv, "g-4_grid64_ef_ckpt_p*", "res.csv")):
        for r in csv.DictReader(open(p)):
            if r["status"] == "terminado":
                m[int(r["row"]), int(r["col"])] = float(r["value"])
            else:
                pend[int(r["row"]), int(r["col"])] = True
    gd = os.path.join(kmc, "g-4")
    fin = np.load(os.path.join(gd, "dip", "final.npy"))
    st = P.load(os.path.join(gd, "kmc.json"))
    ps = P.st_pseudo(st)
    med = np.array([P.to_log(st, *k) for k in st["known_d"] if k not in ps]).reshape(-1, 2)
    pse = np.array([P.to_log(st, *k) for k in st["known_d"] if k in ps]).reshape(-1, 2)
    n = fin.shape[0]
    idx = np.rint(np.arange(RES) * (n - 1) / (RES - 1)).astype(int)  # mismo (log Ξ, log ℓ): las dos grillas van de borde a borde
    fuera = np.linspace(-4, 2, RES) < lmin - 0.06  # columnas debajo del corte (la de -3.05 queda)
    m[:, fuera] = np.nan
    pend[:, fuera] = False
    dif = fin[idx][:, idx] - m
    ok = np.isfinite(dif)
    rms, mae, frac = np.sqrt(np.mean(dif[ok] ** 2)), np.mean(np.abs(dif[ok])), 100 * np.mean(np.abs(dif[ok]) > 0.1)

    fig, axs = plt.subplots(1, 3, figsize=(20, 6.4))
    gris = ListedColormap(["#9a9a9a"])
    axs[0].imshow(np.where(pend, 1.0, np.nan), extent=EXT, cmap=gris, aspect="auto")
    im = axs[0].imshow(m, extent=EXT, cmap="viridis", vmin=0, vmax=1, aspect="auto")
    axs[0].set_title("KMC crudo 64×64: %d corridas terminadas\n(gris: %d todavía corriendo)"
                     % (ok.sum(), pend.sum()), fontsize=11)
    plt.colorbar(im, ax=axs[0], fraction=0.046, pad=0.03).set_label("SoC máx")
    im = axs[1].imshow(fin, extent=EXT, cmap="viridis", vmin=0, vmax=1, aspect="auto")
    axs[1].scatter(med[:, 1], med[:, 0], s=14, c="w", edgecolor="k", lw=0.5, label="medido (%d)" % len(med))
    axs[1].scatter(pse[:, 1], pse[:, 0], s=26, marker="x", c="r", lw=1.3, label="pseudo (%d)" % len(pse))
    axs[1].legend(loc="lower right", fontsize=9)
    axs[1].set_title("reconstrucción 128×128 con 96 puntos KMC (TPS + DIP)", fontsize=11)
    plt.colorbar(im, ax=axs[1], fraction=0.046, pad=0.03).set_label("SoC máx")
    axs[2].imshow(np.where(pend, 1.0, np.nan), extent=EXT, cmap=gris, aspect="auto")
    im = axs[2].imshow(dif, extent=EXT, cmap="RdBu_r", vmin=-0.5, vmax=0.5, aspect="auto")
    axs[2].set_title("reconstrucción − crudo\nRMS %.3f · error medio %.3f · %.1f %% de píxeles con |error| > 0.1"
                     % (rms, mae, frac), fontsize=11)
    plt.colorbar(im, ax=axs[2], fraction=0.046, pad=0.03).set_label("Δ SoC")
    for ax in axs:
        ax.set_xlim(max(lmin - 0.05, -4), 2)
        ax.set_xlabel(r"log $\ell$")
        ax.set_ylabel(r"log $\Xi$")
    fig.suptitle("g = −4, KMC corregido: el crudo simulado punto por punto contra la reconstrucción con 96 puntos",
                 fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    out = os.path.join(AQUI, "crudo_vs_rec.png" if lmin <= -4 else "crudo_vs_rec_l%g.png" % lmin)
    fig.savefig(out, dpi=130)
    print(out, "RMS %.3f MAE %.3f >0.1 %.1f%%" % (rms, mae, frac))


if __name__ == "__main__":
    main()
