"""Solo el crudo 64x64 de g=-4 con el KMC corregido (refresco de superficie + `- J1`), para los profes.
Lee `res_p*.csv` (de `kmc_results`) y `fin_nominal.csv` (corridas que llegaron al tiempo nominal sin tocar
el corte y terminaron por NaN, error 2: se marcan con un punto). Columnas log l < -2.5 no se corrieron (gris).
Escribe `mapa.npy` y `crudo_solo.png`.

Uso: python autoexp/kmc/g-4/grid64_refresco/estado_2110/crudo.py
"""
import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = 64
lx = np.linspace(2, -4, RES)
le = np.linspace(-4, 2, RES)


def main():
    m = np.full((RES, RES), np.nan)
    for p in sorted(glob.glob(os.path.join(AQUI, "res_p*.csv"))):
        for r in csv.DictReader(open(p)):
            if r["status"] == "terminado" and r["value"]:
                m[int(r["row"]), int(r["col"])] = float(r["value"])
    np.save(os.path.join(AQUI, "mapa.npy"), m)
    nom = [(int(r["row"]), int(r["col"])) for r in csv.DictReader(open(os.path.join(AQUI, "fin_nominal.csv")))]

    d = 6 / 63 / 2
    cm = plt.get_cmap("viridis").copy()
    cm.set_bad("0.35")
    fig, ax = plt.subplots(figsize=(7, 5.6), constrained_layout=True)
    im = ax.imshow(np.ma.masked_invalid(m), cmap=cm, vmin=0, vmax=1,
                   extent=[le[0] - d, le[-1] + d, lx[-1] - d, lx[0] + d], aspect="auto", interpolation="nearest")
    ii, jj = np.nonzero(~np.isfinite(m))
    ax.scatter(le[jj], lx[ii], s=4, c="w", linewidths=0, label="no simulado (%d)" % len(ii))
    if nom:
        ii, jj = np.array(nom).T
        ax.scatter(le[jj], lx[ii], s=6, c="r", linewidths=0,
                   label="llegó al tiempo nominal sin tocar el corte (%d)" % len(nom))
    ax.legend(loc="lower right", fontsize=8, framealpha=0.85)
    n = int(np.isfinite(m).sum())
    ax.set_title("KMC corregido 64×64, g = −4 (%d puntos, 1 réplica)" % n)
    ax.set_xlabel("log ℓ")
    ax.set_ylabel("log Ξ")
    fig.colorbar(im, ax=ax, label="SoC máx")
    out = os.path.join(AQUI, "crudo_solo.png")
    fig.savefig(out, dpi=170)
    print(n, "puntos ->", out)


if __name__ == "__main__":
    main()
