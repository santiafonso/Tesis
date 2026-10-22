"""Prueba g=+4 con el KMC corregido (refresco de superficie + `- J1`, job 433574 en Serafín, 12 puntos x 5 réplicas):
¿el techo de ~0.86 y el "verde" de g=+4 eran el bug? Compara corregido vs viejo (`kmc.json["known"]` de autoexp/kmc/g4,
copiado de Mendieta) vs continuo, y anota los puntos que el loop nuevo (`kmc_ef.json`) ya midió.

Uso: python autoexp/kmc/g4/refresco_prueba/comparacion.py   -> comparacion.png + comparacion.csv en esta carpeta
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from autoexp.oracle import load_truth

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    nuevo = list(csv.DictReader(open(os.path.join(AQUI, "resultados.csv"))))
    viejo = json.load(open(os.path.join(AQUI, "kmc.json")))["known"]
    ef = json.load(open(os.path.join(AQUI, "kmc_ef.json")))["known"]
    cont = load_truth(4.0)
    filas = []
    for r in nuevo:
        key = "%d,%d" % (int(r["row"]), int(r["col"]))
        filas.append(dict(row=int(r["row"]), col=int(r["col"]), logxi=float(r["logxi"]), logell=float(r["logell"]),
                          viejo=viejo.get(key, np.nan), corregido=float(r["value"]), std=float(r["std"]),
                          loop_ef=ef.get(key, np.nan), continuo=cont[int(r["row"]), int(r["col"])]))
    filas.sort(key=lambda f: -f["logxi"])
    with open(os.path.join(AQUI, "comparacion.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(15, 6), constrained_layout=True,
                                   gridspec_kw=dict(width_ratios=[1, 1.5]))
    ax0.imshow(cont, cmap="viridis", vmin=0, vmax=1, extent=[-4, 2, -4, 2], aspect="auto", alpha=0.6)
    for i, f in enumerate(filas):
        ax0.scatter(f["logell"], f["logxi"], s=40, c="w", edgecolors="k")
        ax0.annotate(str(i + 1), (f["logell"], f["logxi"]), xytext=(4, 4), textcoords="offset points", fontsize=9)
    ax0.set_ylim(-4, 2.2)
    ax0.set_xlabel("log ℓ")
    ax0.set_ylabel("log Ξ")
    ax0.set_title("Puntos de la prueba sobre el continuo g = +4")

    x = np.arange(len(filas))
    for k, (lab, c, m) in enumerate([("viejo", "tab:red", "s"), ("corregido", "tab:blue", "o"),
                                     ("continuo", "k", "_")]):
        y = [f[lab] for f in filas]
        ax1.scatter(x, y, marker=m, s=80 if m != "_" else 300, c=c, label={"viejo": "KMC viejo",
                    "corregido": "KMC corregido (5 réplicas)", "continuo": "continuo"}[lab], zorder=3)
    ax1.errorbar(x, [f["corregido"] for f in filas], yerr=[f["std"] for f in filas], fmt="none", c="tab:blue")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["%d\n%.2f\n%.2f" % (i + 1, f["logxi"], f["logell"]) for i, f in enumerate(filas)], fontsize=8)
    ax1.set_xlabel("punto  /  log Ξ  /  log ℓ")
    ax1.set_ylabel("SoC máx")
    ax1.set_ylim(0, 1.02)
    ax1.axvline(5.5, c="0.7", lw=1)
    ax1.text(2.5, 0.08, "meseta", ha="center", color="0.4")
    ax1.text(8.5, 0.95, "acantilado", ha="center", color="0.4")
    ax1.grid(alpha=0.3)
    ax1.legend(loc="center right")
    ax1.set_title("g = +4: KMC viejo vs corregido (refresco de superficie + − J1)")
    out = os.path.join(AQUI, "comparacion.png")
    fig.savefig(out, dpi=110)
    print(out)
    print("%3s %6s %6s %7s %9s %7s %8s" % ("#", "logXi", "logl", "viejo", "corregido", "loop_ef", "continuo"))
    for i, f in enumerate(filas):
        print("%3d %6.2f %6.2f %7.3f %9.3f %7.3f %8.3f" % (i + 1, f["logxi"], f["logell"], f["viejo"], f["corregido"],
                                                          f["loop_ef"], f["continuo"]))


if __name__ == "__main__":
    main()
