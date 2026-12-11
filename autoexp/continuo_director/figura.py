"""Continuo g = 0 y g = -4 para el director (12/11): mapa | reconstrucción con 96 puntos | error.

Reconstrucción = la validada de `autoexp/runs/VAL9_96pts` (sin ruido, sin DIP): grilla 6x5 + bisección del
acantilado + relleno por validación cruzada; TPS por lados del acantilado + monotonía. Es la misma que el panel
"Continuo: reconstruido − crudo" del 4/11 (`kmc_ef_estado/g4_continuo_vs_kmc.py`), pero en todo el dominio
(log l de -4 a 2): 18 (g = 0) y 13 (g = -4) de los 96 puntos están en log l < -3 y cortando no se verían.

Uso (desde ~/Tesis-autoexp):  ./venv/bin/python -m autoexp.continuo_director.figura
-> autoexp/continuo_director/{continuo_g0_g-4.png, g0.png, g-4.png, puntos.csv}
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(AQUI, "..", "runs", "VAL9_96pts")
GS = [("0.0", "g = 0", "g0"), ("-4.0", "g = −4", "g-4")]
EXT = (-4, 2, -4, 2)                 # log l (x) de -4 a 2, log Xi (y) de -4 a 2; fila 0 = log Xi 2
LXI, LEL = np.linspace(2, -4, 128), np.linspace(-4, 2, 128)
VERR = 0.10                          # escala del error: ±0.10 de SoC (máx real 0.067 / 0.042)


def cargar(g):
    T = load_truth(g)
    R = np.load(os.path.join(RUN, "g" + g, "restored.npy")).squeeze()
    q = np.array(json.load(open(os.path.join(RUN, "g" + g, "queries.json")))["points"])
    ij = q[:, :2].astype(int)
    # etapa de cada punto: 30 de grilla, después la bisección (siempre en columnas de la grilla), resto relleno
    cols = set(ij[:30, 1].tolist())
    k = 30
    while k < len(ij) and ij[k, 1] in cols:
        k += 1
    etapa = ["grilla"] * 30 + ["biseccion"] * (k - 30) + ["relleno"] * (len(ij) - k)
    return T, R, ij, q[:, 2], etapa


def panel(ax, m, tipo, pts=None, titulo=""):
    if tipo == "soc":
        im = ax.imshow(m, extent=EXT, cmap="viridis", vmin=0, vmax=1, aspect="auto")
    else:
        im = ax.imshow(m, extent=EXT, cmap="RdBu_r", vmin=-VERR, vmax=VERR, aspect="auto")
    if pts is not None:
        ax.scatter(LEL[pts[:, 1]], LXI[pts[:, 0]], s=16, c="w", edgecolors="k", linewidths=0.6, zorder=3)
    ax.set_title(titulo, fontsize=13)
    ax.set_xlabel(r"log $\ell$", fontsize=11)
    ax.set_ylabel(r"log $\Xi$", fontsize=11)
    ax.set_xticks(range(-4, 3))
    ax.set_yticks(range(-4, 3))
    return im


def fila(axs, g, nombre):
    T, R, ij, _, _ = cargar(g)
    d = R - T
    rms = np.sqrt(np.mean(d ** 2))
    im_s = panel(axs[0], T, "soc", titulo="%s · continuo" % nombre)
    panel(axs[1], R, "soc", pts=ij, titulo="%s · reconstrucción (%d puntos)" % (nombre, len(ij)))
    im_d = panel(axs[2], d, "dif", titulo="%s · error (reconstrucción − continuo)\nRMS %.3f" % (nombre, rms))
    return im_s, im_d, rms


def main():
    # figura conjunta 2 x 3
    fig, axs = plt.subplots(2, 3, figsize=(17, 10.5), constrained_layout=True)
    for r, (g, nombre, _) in enumerate(GS):
        im_s, im_d, rms = fila(axs[r], g, nombre)
        print("%s  RMS %.4f" % (nombre, rms))
    fig.colorbar(im_s, ax=axs[:, :2], shrink=0.6, label="SoC máx")
    fig.colorbar(im_d, ax=axs[:, 2], shrink=0.6, label="Δ SoC", extend="both")
    out = os.path.join(AQUI, "continuo_g0_g-4.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(out)
    # una figura por g (1 x 3), para poner en diapositivas separadas
    for g, nombre, tag in GS:
        fig, axs = plt.subplots(1, 3, figsize=(17, 5.4), constrained_layout=True)
        im_s, im_d, _ = fila(axs, g, nombre)
        fig.colorbar(im_s, ax=axs[:2], shrink=0.9, label="SoC máx")
        fig.colorbar(im_d, ax=axs[2], shrink=0.9, label="Δ SoC", extend="both")
        fig.savefig(os.path.join(AQUI, tag + ".png"), dpi=150)
        plt.close(fig)
    # lista de puntos (por si hace falta), con la etapa en que se eligió cada uno
    with open(os.path.join(AQUI, "puntos.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["g", "orden", "etapa", "log_xi", "log_ell", "soc"])
        for g, _, _ in GS:
            _, _, ij, v, etapa = cargar(g)
            for n, ((i, j), x, e) in enumerate(zip(ij, v, etapa), 1):
                w.writerow([g, n, e, "%.3f" % LXI[i], "%.3f" % LEL[j], "%.4f" % x])
            print("g %s: grilla %d, bisección %d, relleno %d" % (g, etapa.count("grilla"), etapa.count("biseccion"),
                                                                etapa.count("relleno")))


if __name__ == "__main__":
    main()
