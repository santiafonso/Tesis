"""Crudo 64x64 de g=-4 con el KMC corregido, al día: lo de log l >= -2.5 (terminado 21/10, `estado_2110/mapa.npy`) + las
corridas con checkpoint de log l < -2.5 ya terminadas; las que siguen corriendo en gris. Puntos rojos = corridas que
llegaron al tiempo nominal sin tocar el corte (terminan por NaN, error 2): su SoC es el del tiempo nominal (lo verde).
Paneles: crudo | crudo − continuo.

Si la copia trae `g-4_verdes_tope/res.csv` (binario con tope, 4/11), esos puntos reemplazan su valor y dejan de ser rojos.
Uso: python autoexp/kmc_ef_estado/crudo_actual.py <copia liviana de las tandas> [log l mínimo]   (con
     `g-4_grid64_ef_ckpt_p*/res.csv` y `runs/*/datos-*.dat` con las últimas filas válidas; el mínimo, p. ej. -3, recorta
     el eje y el RMS)   -> autoexp/kmc_ef_estado/crudo_actual.png (crudo_actual_l<mín>.png)
"""
import csv
import glob
import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
VIEJO = os.path.join(AQUI, "..", "kmc", "g-4", "grid64_refresco", "estado_2110")
RES = 64
EXT = (-4, 2, -4, 2)
lx = np.linspace(2, -4, RES)
le = np.linspace(-4, 2, RES)


def filas(path):
    out = []
    for line in open(path):
        p = line.split()
        try:
            v = [float(x) for x in p[:5]]
        except ValueError:
            continue
        if len(v) == 5 and np.isfinite(v).all() and 0 < v[0] <= 1:
            out.append(v)
    return np.array(out).reshape(-1, 5)


def llego_al_nominal(d):
    """True si la corrida terminada se quedó sin tocar el corte hasta el intervalo 200 (fin por NaN)."""
    f = glob.glob(os.path.join(d, "datos-*.dat"))
    r = filas(f[0]) if f else np.zeros((0, 5))
    if len(r) < 2:
        return False
    dt = np.percentile(np.diff(r[:5, 2])[np.diff(r[:5, 2]) > 0], 25)
    return r[:5, 2].max() >= 199.5 * dt


def main():
    liv = sys.argv[1]
    m = np.load(os.path.join(VIEJO, "mapa.npy"))
    nom = [(int(r["row"]), int(r["col"])) for r in csv.DictReader(open(os.path.join(VIEJO, "fin_nominal.csv")))]
    pend = np.zeros((RES, RES), bool)
    for p in sorted(glob.glob(os.path.join(liv, "g-4_grid64_ef_ckpt_p*", "res.csv"))):
        for r in csv.DictReader(open(p)):
            i, j = int(r["row"]), int(r["col"])
            if r["status"] == "terminado":
                m[i, j] = float(r["value"])
                if llego_al_nominal(os.path.join(os.path.dirname(p), "runs", "g-4_r%03d_c%03d_k1" % (i, j))):
                    nom.append((i, j))
            else:
                pend[i, j] = True
    tope = os.path.join(liv, "g-4_verdes_tope", "res.csv")
    ntope = 0
    if os.path.exists(tope):
        for r in csv.DictReader(open(tope)):
            if r["status"] == "terminado":
                i, j = int(r["row"]), int(r["col"])
                m[i, j] = float(r["value"])
                nom = [x for x in nom if x != (i, j)]
                ntope += 1
    lmin = float(sys.argv[2]) if len(sys.argv) > 2 else None
    con = load_truth("-4.0")
    n = con.shape[0]
    con64 = con[(np.arange(RES) * n // RES + n // (2 * RES))][:, (np.arange(RES) * n // RES + n // (2 * RES))]
    nom = np.array(sorted(set(nom))).reshape(-1, 2)
    if lmin is not None:  # columnas con log l < lmin fuera (eje y métricas)
        fuera = le < lmin - 1e-6
        m[:, fuera] = np.nan
        pend[:, fuera] = False
        nom = nom[~fuera[nom[:, 1]]] if len(nom) else nom
    hechos = int(np.isfinite(m).sum())
    total = RES * int((le >= lmin - 1e-6).sum()) if lmin is not None else RES * RES

    fig, axs = plt.subplots(1, 2, figsize=(15, 6.6))
    gris = ListedColormap(["#9a9a9a"])
    dif = m - con64
    for ax, img, cm, lim, tit in ((axs[0], m, "viridis", (0, 1), "KMC crudo (1 réplica por punto)"),
                                  (axs[1], dif, "RdBu_r", (-0.5, 0.5), "KMC crudo − continuo (RMS %.3f en lo terminado)"
                                   % np.sqrt(np.nanmean(dif ** 2)))):
        ax.imshow(np.where(pend, 1.0, np.nan), extent=EXT, cmap=gris, aspect="auto")
        im = ax.imshow(img, extent=EXT, cmap=cm, vmin=lim[0], vmax=lim[1], aspect="auto")
        ax.scatter(le[nom[:, 1]], lx[nom[:, 0]], s=9, c="r", lw=0, label="llegó al tiempo nominal sin tocar el corte (%d)"
                   % len(nom))
        ax.axvline(-2.5, color="w", ls="--", lw=0.8)
        if lmin is not None:
            ax.set_xlim(lmin - 0.05, EXT[1])
        ax.set_title(tit, fontsize=11)
        ax.set_xlabel(r"log $\ell$")
        ax.set_ylabel(r"log $\Xi$")
        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03).set_label("SoC máx" if cm == "viridis" else "Δ SoC")
    axs[0].legend(loc="lower right", fontsize=8.5, handles=axs[0].get_legend_handles_labels()[0] +
                  [plt.Rectangle((0, 0), 1, 1, fc="#9a9a9a")],
                  labels=axs[0].get_legend_handles_labels()[1] + ["con checkpoint, corriendo (%d)" % pend.sum()],
                  title="%d rehechos con tope (ya no rojos)" % ntope if ntope else None, title_fontsize=8.5)
    fig.suptitle("Crudo 64×64, g = −4, KMC corregido: %d / %d terminados (estado al %s)"
                 % (hechos, total, time.strftime("%d/%m %H:%M")), fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = os.path.join(AQUI, "crudo_actual.png" if lmin is None else "crudo_actual_l%g.png" % lmin)
    fig.savefig(out, dpi=130)
    print(out, "| nominal:", len(nom))


if __name__ == "__main__":
    main()
