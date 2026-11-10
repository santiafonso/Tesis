"""g=-4, para Maxi (3/11): continuo y KMC, cada uno crudo (denso) y reconstruido con 96 puntos, recortado a log l >= -3.

Fila 1 continuo: crudo (galpynostatic 128x128) | reconstrucción 96 pts (TPS, VAL9_96pts) | reconstruido − crudo
Fila 2 KMC:      crudo (64x64 punto por punto) | reconstrucción 96 pts (TPS + DIP)        | reconstruido − crudo
Fila 3: crudo KMC − crudo continuo (la física) y reconstruido KMC − reconstruido continuo (lo que se ve con 96 puntos).

Uso: python -m autoexp.kmc_ef_estado.g4_continuo_vs_kmc <copia de kmc_ef> <copia liviana con g-4_grid64_ef_ckpt_p*/res.csv>
     -> autoexp/kmc_ef_estado/g4_continuo_vs_kmc.png
"""
import csv
import glob
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from autoexp import kmc_planner as P  # noqa: E402
from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(AQUI, "..", ".."))
VIEJO = os.path.join(AQUI, "..", "kmc", "g-4", "grid64_refresco", "estado_2110", "mapa.npy")
CONT_REC = os.path.join(REPO, "autoexp", "runs", "VAL9_96pts", "g-4.0")
EXT = (-4, 2, -4, 2)
LMIN = -3.0
GRIS = ListedColormap(["#9a9a9a"])


def a64(m):
    n = m.shape[0]
    idx = np.rint(np.arange(64) * (n - 1) / 63).astype(int)
    return m[idx][:, idx]


def main():
    kmc, liv = sys.argv[1], sys.argv[2]
    # KMC crudo
    k_crudo = np.load(VIEJO)
    pend = np.zeros((64, 64), bool)
    for p in glob.glob(os.path.join(liv, "g-4_grid64_ef_ckpt_p*", "res.csv")):
        for r in csv.DictReader(open(p)):
            i, j = int(r["row"]), int(r["col"])
            if r["status"] == "terminado":
                k_crudo[i, j] = float(r["value"])
            else:
                k_crudo[i, j] = np.nan
                pend[i, j] = True
    fuera = np.linspace(-4, 2, 64) < LMIN - 0.06
    k_crudo[:, fuera] = np.nan
    pend[:, fuera] = False
    # KMC reconstruido + puntos
    gd = os.path.join(kmc, "g-4")
    k_rec = np.load(os.path.join(gd, "dip", "final.npy"))
    st = P.load(os.path.join(gd, "kmc.json"))
    ps = P.st_pseudo(st)
    k_pts = np.array([P.to_log(st, *k) for k in st["known_d"]]).reshape(-1, 2)
    k_pse = np.array([P.to_log(st, *k) for k in st["known_d"] if k in ps]).reshape(-1, 2)
    k_med = np.array([P.to_log(st, *k) for k in st["known_d"] if k not in ps]).reshape(-1, 2)
    k_ctl = np.loadtxt(os.path.join(gd, "control.csv"), delimiter=",", skiprows=1, usecols=(2, 3), ndmin=2)
    # continuo crudo y reconstruido + puntos
    c_crudo = load_truth("-4.0")
    c_rec = np.load(os.path.join(CONT_REC, "restored.npy")).squeeze()
    q = np.array(json.load(open(os.path.join(CONT_REC, "queries.json")))["points"])
    lx, le = np.linspace(2, -4, 128), np.linspace(-4, 2, 128)
    c_pts = np.c_[lx[q[:, 0].astype(int)], le[q[:, 1].astype(int)]]

    # todo a la grilla 64 del crudo KMC para comparar
    C, CR, K, KR = a64(c_crudo), a64(c_rec), k_crudo, a64(k_rec)
    ok = np.isfinite(K)
    ok_c = ~np.zeros_like(ok)
    ok_c[:, fuera] = False

    def rms(d, m):
        return np.sqrt(np.mean(d[m] ** 2))

    def mascara(m):
        m = m.copy()
        m[:, fuera] = np.nan
        return m

    fig, axs = plt.subplots(3, 3, figsize=(17, 15), constrained_layout=True)
    paneles = [
        (axs[0, 0], mascara(C), "Continuo crudo (galpynostatic, denso)", None, "soc"),
        (axs[0, 1], mascara(CR), "Continuo reconstruido con %d puntos" % len(c_pts), c_pts, "soc"),
        (axs[0, 2], mascara(CR - C), "Continuo: reconstruido − crudo\nRMS %.3f" % rms(CR - C, ok_c), None, "dif"),
        (axs[1, 0], K, "KMC crudo (%d corridas, una por píxel)\ngris: %d todavía corriendo" % (ok.sum(), pend.sum()),
         None, "soc"),
        (axs[1, 1], mascara(KR), "KMC reconstruido con %d puntos" % len(k_pts), "kmc", "soc"),
        (axs[1, 2], KR - K, "KMC: reconstruido − crudo\nRMS %.3f" % rms(KR - K, ok), None, "dif"),
        (axs[2, 0], K - C, "KMC crudo − continuo crudo\nRMS %.3f" % rms(K - C, ok), None, "dif"),
        (axs[2, 1], mascara(KR - CR), "KMC reconstruido − continuo reconstruido\nRMS %.3f"
         % rms(KR - CR, ok_c), None, "dif"),
    ]
    nombres = ["continuo_crudo", "continuo_reconstruido", "continuo_rec_menos_crudo", "kmc_crudo",
               "kmc_reconstruido", "kmc_rec_menos_crudo", "kmc_menos_continuo_crudo", "kmc_menos_continuo_rec"]
    con_gris = {"kmc_crudo", "kmc_rec_menos_crudo", "kmc_menos_continuo_crudo"}

    def dibujar(ax, m, tit, pts, tipo, gris):
        if gris:
            ax.imshow(np.where(pend, 1.0, np.nan), extent=EXT, cmap=GRIS, aspect="auto")
        if tipo == "soc":
            im = ax.imshow(m, extent=EXT, cmap="viridis", vmin=0, vmax=1, aspect="auto")
        else:
            im = ax.imshow(m, extent=EXT, cmap="RdBu_r", vmin=-0.5, vmax=0.5, aspect="auto")
        if isinstance(pts, str):
            ax.scatter(k_med[:, 1], k_med[:, 0], s=14, c="w", edgecolor="k", lw=0.5,
                       label="simulado (%d)" % len(k_med))
            ax.scatter(k_pse[:, 1], k_pse[:, 0], s=22, facecolors="none", edgecolors="r", lw=1.2,
                       label="pseudo (cortado, cota) (%d)" % len(k_pse))
            ax.scatter(k_ctl[:, 1], k_ctl[:, 0], marker="^", s=22, facecolors="#ff9f1c", edgecolors="k", lw=0.5,
                       label="control, no usado (%d)" % len(k_ctl))
            ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3, fontsize=8, frameon=False)
        elif pts is not None:
            ax.scatter(pts[:, 1], pts[:, 0], s=12, c="w", edgecolor="k", lw=0.5)
        ax.set_title(tit, fontsize=12)
        ax.set_xlim(LMIN - 0.05, 2)
        ax.set_xlabel(r"log $\ell$")
        ax.set_ylabel(r"log $\Xi$")
        return im

    sep = os.path.join(AQUI, "g4_paneles")
    os.makedirs(sep, exist_ok=True)
    for (ax, m, tit, pts, tipo), nom in zip(paneles, nombres):
        im = dibujar(ax, m, tit, pts, tipo, nom in con_gris)
        if tipo == "soc":
            im_s = im
        else:
            im_d = im
        f1, a1 = plt.subplots(figsize=(6.4, 5.2), constrained_layout=True)
        i1 = dibujar(a1, m, "g = −4 · " + tit, pts, tipo, nom in con_gris)
        f1.colorbar(i1, ax=a1, label="SoC máx" if tipo == "soc" else "Δ SoC")
        f1.savefig(os.path.join(sep, nom + ".png"), dpi=150)
        plt.close(f1)
    axs[2, 2].axis("off")
    fig.colorbar(im_s, ax=axs[:2, 1], shrink=0.8, label="SoC máx")
    fig.colorbar(im_d, ax=axs[:2, 2], shrink=0.8, label="Δ SoC")
    fig.colorbar(im_d, ax=axs[2, 1], shrink=0.9, label="Δ SoC")
    fig.suptitle("g = −4: continuo vs KMC, crudo y reconstruido con 96 puntos", fontsize=15)
    out = os.path.join(AQUI, "g4_continuo_vs_kmc.png")
    fig.savefig(out, dpi=120)
    print(out)
    print("RMS cont rec-crudo %.3f | KMC rec-crudo %.3f | KMC-cont crudo %.3f | KMC-cont rec %.3f | KMC term %d pend %d"
          % (rms(CR - C, ok_c), rms(KR - K, ok), rms(K - C, ok), rms(KR - CR, ok_c), ok.sum(), pend.sum()))


if __name__ == "__main__":
    main()
