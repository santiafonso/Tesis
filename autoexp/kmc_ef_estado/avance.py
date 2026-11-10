"""Avance de todo lo que corre con el KMC corregido, en una imagen: barras de los 13 g (`autoexp/kmc_ef/`), el crudo
64x64 de g=-4 (lo viejo de log l >= -2.5 + las 4 partes con checkpoint) y los pseudo con checkpoint, y abajo el mapa
de cada g (como `plan.py`).

Uso: python autoexp/kmc_ef_estado/avance.py <copia de kmc_ef> <copia liviana de las tandas de Serafín> [nota]
     La copia liviana tiene `<tanda>/res.csv` de `kmc_results` para g-4_grid64_ef_ckpt_p{1..4} y ef_pseudo_ckpt_0{1,2,3,4a,4b,4c}.
     -> avance.png
"""
import csv
import glob
import json
import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

from autoexp.kmc_ef_estado.plan import GS, coords
from autoexp.kmc_results import read_datos
from autoexp.oracle import load_truth

AQUI = os.path.dirname(os.path.abspath(__file__))
CRUDO_VIEJO = os.path.join(AQUI, "..", "kmc", "g-4", "grid64_refresco", "estado_2110", "mapa.npy")
FIN_NOMINAL = os.path.join(AQUI, "..", "kmc", "g-4", "grid64_refresco", "estado_2110", "fin_nominal.csv")
L_MIN = -3.06  # corte de Maxi (2/11): log l >= -3
RES = 64
C_MED, C_PSEUDO, C_PEND, C_FALTA = "#2a9d8f", "#e9a23b", "#b8b8b8", "white"


def leer(p):
    return list(csv.DictReader(open(p)))


def barras_g(ax, src):
    tot = np.zeros(4, int)
    for i, g in enumerate(GS):
        st = json.load(open(os.path.join(src, "g%d" % g, "kmc.json")))
        n_ps = len(st.get("pseudo", []))
        n_med = len(st.get("known", {})) - n_ps
        n_pend = len(st.get("pending", []))
        n_falta = st.get("budget", 96) - n_med - n_ps - n_pend
        izq = 0
        for n, c, h in ((n_med, C_MED, None), (n_ps, C_PSEUDO, None), (n_pend, C_PEND, "///"), (n_falta, C_FALTA, None)):
            ax.barh(i, n, left=izq, color=c, edgecolor="0.3", linewidth=0.6, hatch=h)
            izq += n
        ax.text(n_med + n_ps + 1, i, "%d" % (n_med + n_ps), va="center", fontsize=9)
        tot += (n_med, n_ps, n_pend, n_falta)
    ax.set_yticks(range(len(GS)), ["g = %+d" % g for g in GS])
    ax.invert_yaxis()
    ax.set_xlim(0, 96)
    ax.axvline(96, color="k", lw=1)
    ax.set_xlabel("puntos (de 96 por g)")
    ax.legend([Patch(fc=C_MED, ec="0.3"), Patch(fc=C_PSEUDO, ec="0.3"), Patch(fc=C_PEND, ec="0.3", hatch="///"),
               Patch(fc=C_FALTA, ec="0.3")],
              ["medido (%d)" % tot[0], "pseudo, cota (%d)" % tot[1], "tanda cortada (%d)" % tot[2],
               "falta (%d)" % tot[3]], loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4, fontsize=9, frameon=False)
    ax.set_title("Reconstrucción 13 g: %d / %d (%.0f %%)" % (tot[0] + tot[1], 96 * len(GS),
                                                          100 * (tot[0] + tot[1]) / (96 * len(GS))), fontsize=12)


def _fin_nan(d):
    """Fin por NaN (llegó a los 200 intervalos sin tocar el corte). Índice del último intervalo válido = t/dt + 1/2
    (anda con la copia liviana; validado 8/11 contra los datos completos: 97/97). OJO: el criterio viejo
    "E final > -0.13 V" marca también 239 corridas que terminaron por corte en el intervalo que no se imprime."""
    f = glob.glob(os.path.join(d, "datos-*.dat"))
    rows = read_datos(f[0]) if f else []
    if len(rows) < 2:
        return False
    return round(rows[-1][2] / (rows[-1][2] - rows[-2][2]) + 0.5) >= 200


def crudo(ax, lv):
    m = np.load(CRUDO_VIEJO)
    n_viejo = int(np.isfinite(m).sum())
    curso = np.zeros((RES, RES), bool)
    nan = np.zeros((RES, RES), bool)
    for r in leer(FIN_NOMINAL):  # crudo viejo (log l >= -2.5) que terminó por NaN
        nan[int(r["row"]), int(r["col"])] = True
    n_ck = n_tot = 0
    for k in range(1, 5):
        t = os.path.join(lv, "g-4_grid64_ef_ckpt_p%d" % k)
        for r in leer(os.path.join(t, "res.csv")):
            i, j = int(r["row"]), int(r["col"])
            n_tot += 1
            if r["status"] == "terminado" and r["value"]:
                m[i, j] = float(r["value"])
                n_ck += 1
                nan[i, j] = _fin_nan(os.path.join(t, "runs", "g-4_r%03d_c%03d_k1" % (i, j)))
            else:
                curso[i, j] = True
    verdes = np.zeros((RES, RES), bool)
    pv = os.path.join(lv, "g-4_verdes_tope", "res.csv")
    if os.path.exists(pv):
        for r in leer(pv):
            if r["status"] == "terminado" and r["value"]:
                i, j = int(r["row"]), int(r["col"])
                m[i, j] = float(r["value"])
                verdes[i, j], nan[i, j] = True, False
    d = 6 / 63 / 2
    kw = dict(extent=[-4 - d, 2 + d, -4 - d, 2 + d], aspect="auto", interpolation="nearest")
    cm = plt.get_cmap("viridis").copy()
    cm.set_bad("0.85")
    ax.imshow(m, cmap=cm, vmin=0, vmax=1, **kw)
    ax.imshow(np.where(curso, 1.0, np.nan), cmap=ListedColormap(["0.55"]), **kw)
    lx = lambda mask: (-4 + 6 * np.nonzero(mask)[1] / 63, 2 - 6 * np.nonzero(mask)[0] / 63)
    ax.scatter(*lx(nan), s=7, marker="o", c="#e63946", linewidths=0, zorder=3)
    ax.scatter(*lx(verdes), s=26, marker="s", facecolors="none", edgecolors="w", linewidths=1.1, zorder=4)
    ax.axvline(-2.5, color="w", lw=1, ls="--")
    ax.set_xlim(L_MIN - d, 2 + d)
    ax.set_xlabel("log ℓ")
    ax.set_ylabel("log Ξ")
    hs = [Patch(fc="0.85"), plt.Line2D([], [], ls="", marker="o", ms=4, mfc="#e63946", mec="none"),
          plt.Line2D([], [], ls="", marker="s", ms=6, mfc="none", mec="w", mew=1.1)]
    ls = ["sin datos", "fin por NaN: cota, correr con tope (%d)" % nan[:, (np.arange(RES) * 6 / 63 - 4) >= L_MIN - 1e-6].sum(),
          "ya corrido con tope (%d)" % verdes.sum()]
    if curso.any():
        hs.insert(0, Patch(fc="0.55"))
        ls.insert(0, "con checkpoint, sin terminar (%d)" % curso.sum())
    leg = ax.legend(hs, ls, loc="lower right", fontsize=8, framealpha=0.9)
    leg.get_frame().set_facecolor("0.35")
    for tx in leg.get_texts():
        tx.set_color("w")
    cols = (np.arange(RES) * 6 / 63 - 4) >= L_MIN - 1e-6
    ax.set_title("Crudo 64×64 g = −4 (log ℓ ≥ −3): %d / %d\n(log ℓ −3…−2.5 con checkpoint: %d / %d)"
                 % (np.isfinite(m[:, cols]).sum(), RES * cols.sum(), n_ck, n_tot), fontsize=11)
    return n_viejo


def pseudo(ax, lv):
    hechos, total = {g: 0 for g in GS}, {g: 0 for g in GS}
    for t in ("ef_pseudo_ckpt_01", "ef_pseudo_ckpt_02", "ef_pseudo_ckpt_03", "ef_pseudo_ckpt_04a", "ef_pseudo_ckpt_04b",
              "ef_pseudo_ckpt_04c"):
        for r in leer(os.path.join(lv, t, "res.csv")):
            g = int(float(r["g"]))
            total[g] += 1
            hechos[g] += r["status"] == "terminado"
    gs = [g for g in GS if total[g]]
    y = np.arange(len(gs))
    ax.barh(y, [total[g] for g in gs], color=C_PEND, edgecolor="0.3", lw=0.6, hatch="///")
    ax.barh(y, [hechos[g] for g in gs], color=C_MED, edgecolor="0.3", lw=0.6)
    for i, g in enumerate(gs):
        ax.text(total[g] + 0.3, i, "%d/%d" % (hechos[g], total[g]), va="center", fontsize=9)
    ax.set_yticks(y, ["g = %+d" % g for g in gs])
    ax.invert_yaxis()
    ax.set_xlim(0, max(total.values()) + 3)
    ax.set_xlabel("corridas")
    ax.legend([Patch(fc=C_MED, ec="0.3"), Patch(fc=C_PEND, ec="0.3", hatch="///")],
              ["terminada", "con checkpoint, sin terminar"], loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=9, frameon=False)
    ax.set_title("Pseudo hasta el final (chequeo): %d / %d" % (sum(hechos.values()), sum(total.values())),
                 fontsize=12)


def mapa_g(ax, src, g):
    try:
        ax.imshow(load_truth(float(g)), cmap="viridis", vmin=0, vmax=1, extent=[-4, 2, -4, 2], aspect="auto",
                  alpha=0.45)
    except FileNotFoundError:
        pass
    ax.set_xlim(-4, 2)
    ax.set_ylim(-4, 2)
    st = json.load(open(os.path.join(src, "g%d" % g, "kmc.json")))
    ps = {"%d,%d" % tuple(p) for p in st.get("pseudo", [])}
    med = [(tuple(map(int, k.split(","))), v) for k, v in st.get("known", {}).items() if k not in ps]
    if med:
        x, y = coords([m[0] for m in med])
        ax.scatter(x, y, s=16, c=[m[1] for m in med], cmap="viridis", vmin=0, vmax=1, edgecolors="k",
                   linewidths=0.5, zorder=3)
    if ps:
        x, y = coords([tuple(map(int, p.split(","))) for p in ps])
        ax.scatter(x, y, s=16, marker="x", c="r", linewidths=1, zorder=3)
    if st.get("pending"):
        x, y = coords(st["pending"])
        ax.scatter(x, y, s=34, facecolors="none", edgecolors="w", linewidths=1.3, zorder=4)
    ax.set_title("g = %+d: %d / %d" % (g, len(st.get("known", {})), st.get("budget", 96)), fontsize=10)
    ax.set_xticks([-4, -2, 0, 2])
    ax.set_yticks([-4, -2, 0, 2])
    ax.tick_params(labelsize=7)


def main():
    src, lv = sys.argv[1], sys.argv[2]
    nota = sys.argv[3] if len(sys.argv) > 3 else ""
    fig = plt.figure(figsize=(22, 17))
    gs = fig.add_gridspec(3, 7, height_ratios=[1.5, 1, 1], hspace=0.38, wspace=0.35)
    barras_g(fig.add_subplot(gs[0, 0:3]), src)
    crudo(fig.add_subplot(gs[0, 3:5]), lv)
    pseudo(fig.add_subplot(gs[0, 5:7]), lv)
    for k, g in enumerate(GS):
        mapa_g(fig.add_subplot(gs[1 + k // 7, k % 7]), src, g)
    leg = fig.add_subplot(gs[2, 6])
    leg.axis("off")
    leg.scatter([], [], s=30, c="0.6", edgecolors="k", label="medido (color = SoC KMC)")
    leg.scatter([], [], s=30, marker="x", c="r", label="pseudo (cota)")
    leg.scatter([], [], s=50, facecolors="none", edgecolors="0.3", linewidths=1.3, label="tanda cortada")
    leg.legend(loc="center", fontsize=10, frameon=False, title="mapas: fondo = continuo")
    fig.suptitle("Avance KMC corregido (estado al %s)" % time.strftime("%d/%m %H:%M"), fontsize=17, y=0.955)
    if nota:
        fig.text(0.5, 0.925, nota, ha="center", fontsize=13, color="#c0392b")
    out = os.path.join(AQUI, "avance.png")
    fig.savefig(out, dpi=100, bbox_inches="tight")
    print(out)


if __name__ == "__main__":
    main()
