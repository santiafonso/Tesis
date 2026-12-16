"""Avance 16/12: KMC nuevo (KMC-Galvanostatic-afectados.cpp, 2da capa) contra lo que teniamos (finales_1511_reales).

Lee la copia liviana de Serafin (liviana/p*/runs/g<g>_r<row>_c<col>_k<rep>/), saca el SoC final por punto con
autoexp.kmc_results (mediana de las replicas terminadas) y lo compara, en el mismo pixel, con:
  - viejo_mapa: el mapa final reconstruido (TPS + DIP) de finales_1511_reales/g<g>/dip/final.npy
  - viejo_kmc:  el SoC KMC viejo en ese punto (kmc.json 'known' para los puntos base; resultados_control.csv,
                solo terminados, para los de control)
Solo puntos con todas sus replicas terminadas. Ojo: kmc_results recorta filas validas en log l >= 1.8 (el tiempo
sale con 6 decimales y el corte por "salto de t" lo confunde: pierde ~0.035 de SoC en 58 corridas); pasa igual con
los datos viejos, asi que la comparacion es pareja, pero hay que arreglarlo antes de la pasada final.
Salidas en esta carpeta:
  comparacion.csv, avance_mapas.png (13 g: mapa viejo + puntos nuevos coloreados por la diferencia),
  avance_resumen.png (diferencia por g).
  PYTHONPATH=. python autoexp/kmc_afectados/avance_1612/comparar.py   (desde la raiz)
"""
import csv
import glob
import json
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp.kmc_results import aggregate, read_run  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
VIEJO = os.path.join(REPO, "autoexp", "kmc_ef_estado", "finales_1511_reales")
GS = list(range(-8, 5))
LX = np.linspace(2.0, -4.0, 128)   # filas (arriba = log Xi 2)
LE = np.linspace(-4.0, 2.0, 128)   # columnas
LMIN = -3.0

# --- nuevo ---
dirs = sorted(d for d in glob.glob(os.path.join(HERE, "liviana", "p*", "runs", "g*_r*_c*_k*")) if os.path.isdir(d))
runs = [read_run(d) for d in dirs]
pts = [p for p in aggregate(runs) if p["status"] == "terminado" and p["n_term"] == p["n_runs"]]
origen = {}
for f in glob.glob(os.path.join(HERE, "liviana", "p*", "tanda.csv")):
    for r in csv.DictReader(open(f)):
        origen[(int(r["g"]), int(r["row"]), int(r["col"]))] = r["origen"]

# --- viejo ---
mapa, kmc_viejo = {}, {}
for g in GS:
    gd = os.path.join(VIEJO, "g%d" % g)
    mapa[g] = np.load(os.path.join(gd, "dip", "final.npy"))
    for k, v in json.load(open(os.path.join(gd, "kmc.json")))["known"].items():
        i, j = map(int, k.split(","))
        kmc_viejo[(g, i, j)] = float(v)
    for r in csv.DictReader(open(os.path.join(gd, "resultados_control.csv"))):
        if r["status"] == "terminado":   # las cotas no sirven para comparar
            kmc_viejo.setdefault((g, int(r["row"]), int(r["col"])), float(r["value"]))

filas = []
for p in pts:
    g, i, j = int(p["g"]), p["row"], p["col"]
    filas.append(dict(g=g, row=i, col=j, logxi=round(LX[i], 4), logell=round(LE[j], 4),
                      origen=origen.get((g, i, j), "?"), nuevo=round(p["value"], 4),
                      std_nuevo=round(p["std"], 4) if p["std"] != "" else "", n=p["n_term"],
                      viejo_mapa=round(float(mapa[g][i, j]), 4),
                      viejo_kmc=round(kmc_viejo[(g, i, j)], 4) if (g, i, j) in kmc_viejo else ""))
for f in filas:
    f["dif_mapa"] = round(f["nuevo"] - f["viejo_mapa"], 4)
    f["dif_kmc"] = round(f["nuevo"] - f["viejo_kmc"], 4) if f["viejo_kmc"] != "" else ""
with open(os.path.join(HERE, "comparacion.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)

# --- resumen en texto ---
por_g = defaultdict(list)
for f in filas:
    por_g[f["g"]].append(f)
print("%d puntos terminados (todas las replicas) de %d corridas leidas" % (len(filas), len(runs)))
print("  g   n  | nuevo - mapa viejo: mediana  media  |d| med  p90|d|  max|d| | nuevo - kmc viejo (base): mediana |d|med  n")
for g in GS:
    fs = por_g[g]
    d = np.array([f["dif_mapa"] for f in fs])
    b = np.array([f["dif_kmc"] for f in fs if f["origen"] == "base" and f["dif_kmc"] != ""])
    print("%3d %4d  |  %+.3f  %+.3f  %.3f  %.3f  %.3f  |  %+.3f  %.3f  %d" % (
        g, len(fs), np.median(d), d.mean(), np.median(abs(d)), np.percentile(abs(d), 90), abs(d).max(),
        np.median(b) if len(b) else np.nan, np.median(abs(b)) if len(b) else np.nan, len(b)))
nt = [f for f in filas if max(f["nuevo"], f["viejo_mapa"]) >= 0.02]   # fuera la zona de SoC 0 en los dos
d = np.array([f["dif_mapa"] for f in nt])
k = np.array([f["dif_kmc"] for f in nt if f["dif_kmc"] != ""])
print("no triviales (%d): nuevo - mapa viejo mediana %+.4f |d| med %.4f p90 %.4f | nuevo - kmc viejo (%d) mediana %+.4f "
      "|d| med %.4f p90 %.4f" % (len(nt), np.median(d), np.median(abs(d)), np.percentile(abs(d), 90), len(k),
                                 np.median(k), np.median(abs(k)), np.percentile(abs(k), 90)))
print("  g  n_nt  mediana(nuevo-mapa)  |d|med  | mediana(nuevo-kmc viejo) |d|med")
for g in GS:
    d = np.array([f["dif_mapa"] for f in nt if f["g"] == g])
    k = np.array([f["dif_kmc"] for f in nt if f["g"] == g and f["dif_kmc"] != ""])
    print("%3d %4d  %+.4f  %.4f  |  %+.4f  %.4f" % (g, len(d), np.median(d), np.median(abs(d)), np.median(k), np.median(abs(k))))
d = np.array([f["dif_mapa"] for f in filas])
print("todos: mediana %+.3f, media %+.3f, |d| mediana %.3f, p90 %.3f, >0.1: %d de %d" % (
    np.median(d), d.mean(), np.median(abs(d)), np.percentile(abs(d), 90), (abs(d) > 0.1).sum(), len(d)))
s = [f["std_nuevo"] for f in filas if f["std_nuevo"] != ""]
print("dispersion entre replicas nuevas: %.4f (rms de std, %d puntos)" % (np.sqrt(np.mean(np.square(s))), len(s)))

# --- figura 1: 13 mapas viejos con los puntos nuevos coloreados por la diferencia ---
VM = 0.2
ext = [-4 - 3 / 127, 2 + 3 / 127, -4 - 3 / 127, 2 + 3 / 127]
fig, axs = plt.subplots(2, 7, figsize=(19, 6.6), constrained_layout=True)
axs = list(axs.ravel())
for ax, g in zip(axs, GS):
    ax.imshow(mapa[g], cmap="gray", vmin=0, vmax=1, extent=ext, aspect="auto", interpolation="nearest", alpha=0.85)
    fs = sorted(por_g[g], key=lambda f: abs(f["dif_mapa"]))
    sc = ax.scatter([f["logell"] for f in fs], [f["logxi"] for f in fs], c=[f["dif_mapa"] for f in fs], cmap="RdBu_r",
                    vmin=-VM, vmax=VM, s=22, edgecolors="k", linewidths=0.3)
    ax.set_title("g = %+d" % g if g else "g = 0", fontsize=11)
    ax.set_xlim(LMIN, 2)
    ax.set_ylim(-4, 2)
    ax.set_xticks([-3, -2, -1, 0, 1, 2])
    ax.tick_params(labelsize=7)
    ax.set_xlabel("log ℓ", fontsize=8, labelpad=1)
    if GS.index(g) % 7 == 0:
        ax.set_ylabel("log Ξ", fontsize=9)
axs[-1].axis("off")
fig.colorbar(sc, ax=axs[:-1], shrink=0.8, extend="both", label="SoC nuevo − SoC del mapa anterior")
axs[-1].text(0.5, 0.5, "fondo: mapa reconstruido anterior\n(gris, negro = 0, blanco = 1)\n\n"
             "puntos: KMC con la 2da capa\n(ya simulados, 16/12)\n\nrojo: carga más que antes\nazul: carga menos",
             ha="center", va="center", fontsize=11, transform=axs[-1].transAxes)
fig.savefig(os.path.join(HERE, "avance_mapas.png"), dpi=150)
plt.close(fig)

# --- figura 2: diferencia por g ---
fig, ax = plt.subplots(figsize=(10, 4.4), constrained_layout=True)
rng = np.random.default_rng(0)
for g in GS:
    d = np.array([f["dif_mapa"] for f in por_g[g]])
    ax.scatter(g + rng.uniform(-0.25, 0.25, len(d)), d, s=6, c="0.55", alpha=0.6, linewidths=0)
    q1, q2, q3 = np.percentile(d, [25, 50, 75])
    ax.plot([g - 0.32, g + 0.32], [q2, q2], c="#d62728", lw=2.2)
    ax.plot([g, g], [q1, q3], c="#d62728", lw=1.2)
ax.axhline(0, c="k", lw=0.7)
ax.set_xticks(GS)
ax.set_ylim(-0.2, 0.2)
ax.set(xlabel="g", ylabel="SoC nuevo − SoC del mapa anterior",
       title="Puntos ya simulados con la 2da capa (rojo: mediana y cuartiles por g)")
ax.grid(alpha=0.3)
fig.savefig(os.path.join(HERE, "avance_resumen.png"), dpi=150)
plt.close(fig)
