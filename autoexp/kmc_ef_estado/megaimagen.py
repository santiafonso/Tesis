"""Imagen final para los directores: resultado + comparación + puntos simulados, sin datos de diagnóstico.

Arriba (13 columnas, una por g): continuo | KMC reconstruido con sus puntos simulados | KMC − continuo.
Abajo: g = −4 crudo 64×64 | reconstrucción con 96 puntos | reconstrucción − crudo  ·  puntos de control (KMC
simulado, no usado) contra la reconstrucción: reconstruido vs simulado y la diferencia por g.
Todo recortado a log ℓ >= LMIN (−3, corte de Maxi del 2/11).

Uso: python autoexp/kmc_ef_estado/megaimagen.py [copia de kmc_ef] [liviana del crudo]
     (default: finales_0911_reales/ y liviana_0911/; el control sale de control.csv + resultados_control.csv
     de cada g)   -> autoexp/kmc_ef_estado/megaimagen.png
"""
import csv
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp import kmc_planner as P  # noqa: E402
from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
KMC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "finales_0911_reales")
LIV = sys.argv[2] if len(sys.argv) > 2 else os.path.join(AQUI, "liviana_0911")
VIEJO = os.path.join(AQUI, "..", "kmc", "g-4", "grid64_refresco", "estado_2110", "mapa.npy")
LMIN = -3.0
GS = list(range(-8, 5))
EXT = (-4, 2, -4, 2)  # log ℓ izq, der, log Ξ abajo, arriba
SOC = dict(cmap="viridis", vmin=0, vmax=1)
DIF = dict(cmap="RdBu_r", vmin=-0.5, vmax=0.5)


def gtxt(g):
    return "g = %s" % ("%+d" % g if g else "0").replace("-", "−")


def puntos(st):
    """(log Ξ, log ℓ) de todos los puntos KMC usados en la reconstrucción (medidos y cotas, sin distinguir)."""
    return np.array([P.to_log(st, *k) for k in st["known_d"]]).reshape(-1, 2)


def crudo():
    """Crudo 64×64 de g=−4: log ℓ >= −2.5 del 21/10 + las corridas con checkpoint + los verdes rehechos con tope."""
    m = np.load(VIEJO)
    for p in sorted(glob.glob(os.path.join(LIV, "g-4_grid64_ef_ckpt_p*", "res.csv"))) + \
            [os.path.join(LIV, "g-4_verdes_tope", "res.csv")]:
        for r in csv.DictReader(open(p)):
            if r["status"] == "terminado":
                m[int(r["row"]), int(r["col"])] = float(r["value"])
    m[:, np.linspace(-4, 2, 64) < LMIN - 0.06] = np.nan  # la columna −3.05 queda
    return m


def panel(ax, img, kw, pts=None, ejes=(True, True), grande=False):
    im = ax.imshow(np.clip(img, 0, 1) if kw is SOC else img, extent=EXT, aspect="auto", interpolation="nearest", **kw)
    if pts is not None:
        ax.scatter(pts[:, 1], pts[:, 0], s=5, c="w", edgecolors="k", linewidths=0.25)
    ax.set_xlim(LMIN, 2)
    ax.set_ylim(-4, 2)
    ax.set_xticks(([-3, -2, -1, 0, 1, 2] if grande else [-2, 0, 2]) if ejes[0] else [])
    ax.set_yticks([-4, -2, 0, 2] if ejes[1] else [])
    ax.tick_params(labelsize=8, length=2, pad=1)
    return im


def main():
    fig = plt.figure(figsize=(26, 15))
    top = fig.add_gridspec(3, 13, left=0.045, right=0.955, top=0.94, bottom=0.44, hspace=0.12, wspace=0.08)
    filas = ("continuo", "KMC\n(reconstruido, ● puntos simulados)", "KMC − continuo")
    for k, g in enumerate(GS):
        gd = os.path.join(KMC, "g%d" % g)
        st = P.load(os.path.join(gd, "kmc.json"))
        fin = np.load(os.path.join(gd, "dip", "final.npy"))
        con = load_truth("%.1f" % g)
        for r, (img, kw, pts) in enumerate(((con, SOC, None), (fin, SOC, puntos(st)), (fin - con, DIF, None))):
            ax = fig.add_subplot(top[r, k])
            im = panel(ax, img, kw, pts, ejes=(r == 2, k == 0))
            if r == 0:
                ax.set_title(gtxt(g), fontsize=13)
            if k == 0:
                ax.set_ylabel(filas[r] + "\n\nlog Ξ", fontsize=11)
            if r == 2:
                ax.set_xlabel("log ℓ", fontsize=9, labelpad=1)
            if k == 12 and r in (1, 2):
                cax = ax.inset_axes((1.08, 0.0, 0.09, 1.0 if r == 2 else 2.135))  # SoC: filas 0-1
                fig.colorbar(im, cax=cax).set_label("KMC − continuo (SoC)" if r == 2 else "SoC máx", fontsize=10)

    # abajo: crudo vs reconstrucción en g = −4
    m = crudo()
    gd = os.path.join(KMC, "g-4")
    st = P.load(os.path.join(gd, "kmc.json"))
    fin = np.load(os.path.join(gd, "dip", "final.npy"))
    idx = np.rint(np.arange(64) * (fin.shape[0] - 1) / 63).astype(int)  # mismo (log Ξ, log ℓ) en las dos grillas
    dif = fin[idx][:, idx] - m
    bot = fig.add_gridspec(1, 3, left=0.045, right=0.53, top=0.36, bottom=0.05, wspace=0.12)
    tits = ("g = −4: KMC simulado punto por punto\n(crudo 64×64, %d simulaciones)" % np.isfinite(m).sum(),
            "g = −4: reconstrucción con %d puntos simulados" % len(st["known_d"]),
            "reconstrucción − crudo")
    for c, (img, kw, pts) in enumerate(((m, SOC, None), (fin, SOC, puntos(st)), (dif, DIF, None))):
        ax = fig.add_subplot(bot[0, c])
        panel(ax, img, kw, pts, ejes=(True, c == 0), grande=True)
        ax.set_title(tits[c], fontsize=11.5)
        ax.set_xlabel("log ℓ", fontsize=10)
        if c == 0:
            ax.set_ylabel("log Ξ", fontsize=11)

    # abajo derecha: puntos de control (simulados con KMC, no usados en la reconstrucción) vs reconstruido
    sim, rec, gg = [], [], []
    for g in GS:
        gd = os.path.join(KMC, "g%d" % g)
        fin_g = np.load(os.path.join(gd, "dip", "final.npy"))
        vals = {(int(r["row"]), int(r["col"])): float(r["value"])
                for r in csv.DictReader(open(os.path.join(gd, "resultados_control.csv"))) if r["status"] == "terminado"}
        for r in csv.DictReader(open(os.path.join(gd, "control.csv"))):
            k = (int(r["row"]), int(r["col"]))
            if k in vals and float(r["logell"]) >= LMIN - 0.06:
                sim.append(vals[k])
                rec.append(fin_g[k])
                gg.append(g)
    sim, rec, gg = np.array(sim), np.array(rec), np.array(gg)
    d = rec - sim
    # un solo gráfico: error medio |reconstruido − simulado| por g, en los puntos simulados que no se usaron
    err_g = np.array([np.mean(np.abs(d[gg == g])) for g in GS])
    ax = fig.add_axes((0.62, 0.09, 0.36, 0.25))
    ax.bar(GS, err_g, color="#4c72b0", width=0.7)
    for g, e in zip(GS, err_g):
        ax.text(g, e + 0.0008, "%.3f" % e, ha="center", va="bottom", fontsize=9.5)
    ax.set_xticks(GS)
    ax.set_xlabel("g", fontsize=12)
    ax.set_ylabel("error medio (SoC)", fontsize=12)
    ax.set_ylim(0, max(err_g) * 1.25)
    ax.set_title("¿Cuánto se equivoca la reconstrucción?\n"
                 "error medio en %d puntos simulados con KMC que no se usaron para reconstruir" % len(d), fontsize=12)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.grid(axis="y", alpha=0.3)

    fig.suptitle("Diagrama de fases KMC (corregido) vs modelo continuo, 13 valores de g", fontsize=18, y=0.985)
    out = os.path.join(AQUI, "megaimagen.png")
    fig.savefig(out, dpi=130)
    print(out, "| crudo: %d pts, RMS rec−crudo %.3f" % (np.isfinite(m).sum(), np.sqrt(np.nanmean(dif ** 2))))


if __name__ == "__main__":
    main()
