"""Figuras de diapositiva de los 13 g con el KMC corregido, recortadas a log ℓ >= LMIN (default -3, pedido de Maxi 2/11).

Uso: python autoexp/kmc_ef_estado/finales_diapo.py [copia de kmc_ef]   (default: autoexp/kmc_ef_estado/finales/)
  -> diapo_mapas.png        13 mapas finales (TPS + DIP) con medidos / pseudo / control, RMS del control en el título
  -> diapo_diferencias.png  13 mapas KMC − continuo
  -> diapo_corrimiento.png  frontera KMC vs continuo en función de g: acantilado (log Ξ) y caída en ℓ (log ℓ)
  -> diapo_resumen.csv      g, RMS control, dB eq., n control, medidos, pseudo, RMS KMC−continuo, corrimientos
"""
import csv
import json
import os
import sys

REPO = "/home/santiafonso/Tesis-autoexp"
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "presentaciones", "presentacion7_10_10"))
import figuras as F  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp.kmc_ef_estado.diff_g import acantilado, caida  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
F.KMC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "finales")
LMIN = float(os.environ.get("LMIN", "-3"))
GS = list(range(-8, 5))
LX = np.linspace(2.0, -4.0, 128)   # filas (arriba = log Ξ 2)
LE = np.linspace(-4.0, 2.0, 128)   # columnas
COLS = LE >= LMIN - 1e-9


def cargar(g):
    st = F.state(g)
    fin = np.load(os.path.join(F.gdir(g), "dip", "final.npy"))
    con = F.load_truth("%.1f" % g)
    c = json.load(open(os.path.join(F.gdir(g), "control.json"))).get("fusion", {})
    cc = np.loadtxt(os.path.join(F.gdir(g), "control.csv"), delimiter=",", skiprows=1, usecols=(2, 3), ndmin=2)
    return st, fin, con, c, cc


def grilla():
    fig, axs = plt.subplots(2, 7, figsize=(19, 6.4), constrained_layout=True)
    axs.ravel()[-1].axis("off")
    return fig, list(axs.ravel())


def recorte(ax):
    ax.set_xlim(LMIN, 2)
    ax.set_xticks([t for t in (-3, -2, -1, 0, 1, 2) if t >= LMIN])
    ax.set_xlabel("log ℓ", fontsize=8, labelpad=1)


D = {g: cargar(g) for g in GS}
filas = []

# 1) mapas finales
fig, axs = grilla()
for ax, g in zip(axs, GS):
    st, fin, con, c, cc = D[g]
    im = F._mapa(ax, fin, st, "")
    ax.scatter(cc[:, 1], cc[:, 0], marker="^", s=18, facecolors="#ff9f1c", edgecolors="k", linewidths=0.4)
    ax.set_title("%s\ncontrol RMS %.3f (%.0f dB)" % (F.gtxt(g), c["rms"], c["psnr_equiv"]), fontsize=10)
    recorte(ax)
    if GS.index(g) % 7 == 0:
        ax.set_ylabel("log Ξ", fontsize=9)
fig.colorbar(im, ax=axs[:-1], shrink=0.8, label="SoC máx")
axs[-1].scatter([], [], s=12, c="w", edgecolors="k", label="medido")
axs[-1].scatter([], [], s=16, facecolors="none", edgecolors="r", label="pseudo (cortado, cota)")
axs[-1].scatter([], [], marker="^", s=22, facecolors="#ff9f1c", edgecolors="k", label="control (no usado)")
axs[-1].legend(loc="center", frameon=False, fontsize=11)
fig.savefig(os.path.join(HERE, "diapo_mapas.png"), dpi=150)
plt.close(fig)

# 2) diferencias con el continuo
fig, axs = grilla()
for ax, g in zip(axs, GS):
    st, fin, con, c, cc = D[g]
    dif = fin - con
    rms = np.sqrt(np.mean(dif[:, COLS] ** 2))
    im = F._mapa(ax, dif, st, "%s · RMS %.2f" % (F.gtxt(g), rms), cmap="RdBu_r", vmin=-0.5, vmax=0.5, pts=False)
    ax.title.set_fontsize(10)
    recorte(ax)
    if GS.index(g) % 7 == 0:
        ax.set_ylabel("log Ξ", fontsize=9)
    ac_k, ac_c = acantilado(fin), acantilado(con)
    ca_k, ca_c = caida(fin), caida(con)
    sel = COLS & (LE <= 0)   # acantilado: columnas donde existe en los dos (log ℓ <= 0)
    d_ac = np.nanmedian((ac_k - ac_c)[sel])
    rows = (LX >= -0.5) & (LX <= 1.3)  # caída en ℓ: filas por encima del acantilado, debajo de la franja de Ξ alto
    d_ca = np.nanmedian((ca_k - ca_c)[rows])
    filas.append(dict(g=g, control_rms=round(c["rms"], 4), control_db=round(c["psnr_equiv"], 1), control_n=c["n"],
                      medidos=F.n_meas(st), pseudo=len(F.pseudo(st)), rms_kmc_continuo=round(rms, 3),
                      corr_acantilado_logxi=round(float(d_ac), 3), corr_caida_logl=round(float(d_ca), 3)))
fig.colorbar(im, ax=axs[:-1], shrink=0.8, label="KMC − continuo (SoC)")
axs[-1].text(0.5, 0.5, "rojo: KMC carga más\nazul: KMC carga menos", ha="center", va="center", fontsize=12,
             transform=axs[-1].transAxes)
fig.savefig(os.path.join(HERE, "diapo_diferencias.png"), dpi=150)
plt.close(fig)

# 3) corrimiento de la frontera vs g
g = np.array([f["g"] for f in filas], float)
ac = np.array([f["corr_acantilado_logxi"] for f in filas])
ca = np.array([f["corr_caida_logl"] for f in filas])
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2), constrained_layout=True)
p = np.polyfit(g, ac, 1)
a1.plot(g, ac, "o-", c="#1f77b4")
a1.plot(g, np.polyval(p, g), "--", c="0.5", lw=1, label="ajuste lineal: %.3f·g %+.2f" % tuple(p))
a1.axhline(0, c="k", lw=0.6)
a1.set(xlabel="g", ylabel="Δ log Ξ (KMC − continuo)",
       title="acantilado (borde de SoC > 0.05)\nmediana en log ℓ ∈ [%g, 0]" % LMIN)
a1.legend(frameon=False)
a2.plot(g, ca, "o-", c="#d62728")
a2.axhline(0, c="k", lw=0.6)
a2.set(xlabel="g", ylabel="Δ log ℓ (KMC − continuo)",
       title="caída en ℓ (SoC = 0.5)\nmediana en log Ξ ∈ [−0.5, 1.3]")
for a in (a1, a2):
    a.set_xticks(range(-8, 5))
    a.grid(alpha=0.3)
fig.savefig(os.path.join(HERE, "diapo_corrimiento.png"), dpi=150)
plt.close(fig)

with open(os.path.join(HERE, "diapo_resumen.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
for f in filas:
    print(f)
