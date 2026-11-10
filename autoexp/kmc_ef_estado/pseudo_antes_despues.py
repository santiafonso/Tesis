"""Las manchas junto al acantilado: mapa con los pseudo (cortados a 8 h) contra el mapa con las mismas corridas terminadas
con checkpoint (tandas `ef_pseudo_ckpt_*`). Las corridas que terminaron por NaN sin tocar el corte (error 2) quedan como cota. Las dos versiones son TPS (misma reconstrucción, sin DIP) para comparar igual
con igual. Recorte log ℓ >= LMIN (default -3).

Uso: python -m autoexp.kmc_ef_estado.pseudo_antes_despues <copia de kmc_ef> <copia liviana con ef_pseudo_ckpt_*/res.csv>
  -> pseudo_antes_despues.png (3 filas x 13 g: con pseudo | con reales | reales - pseudo)
  -> pseudo_antes_despues.csv (por g: chequeados, real - final en esos píxeles, cambio del mapa, control)
     `tps_reales.npy` por g en <copia>/g<g>/ (para rehacer DIP después).
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp import kmc_planner as P  # noqa: E402
from autoexp.kmc_ef_estado.armar_reales import aplicar, reales  # noqa: E402
from autoexp.kmc_ef_estado.pseudo_chequeo import leer, rms_control  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
LMIN = float(os.environ.get("LMIN", "-3"))
GS = list(range(-8, 5))
LE = np.linspace(-4.0, 2.0, 128)
COLS = LE >= LMIN - 1e-9
EXT = (-4, 2, -4, 2)


def main():
    kmc, liv = sys.argv[1], sys.argv[2]
    real = reales(liv)
    fig, axs = plt.subplots(3, len(GS), figsize=(2.3 * len(GS) + 1.2, 8.2), constrained_layout=True)
    filas = []
    for k, g in enumerate(GS):
        gd = os.path.join(kmc, "g%d" % g)
        st = P.load(os.path.join(gd, "kmc.json"))
        ps = P.st_pseudo(st)
        chk = [(i, j, real[(g, i, j)][0]) for i, j in sorted(ps) if (g, i, j) in real and not real[(g, i, j)][1]]
        st2 = P.load(os.path.join(gd, "kmc.json"))
        aplicar(st2, g, real)
        tps0, _ = P.reconstruct(st)
        tps1, _ = P.reconstruct(st2)
        np.save(os.path.join(gd, "tps_reales.npy"), tps1)
        final = np.load(os.path.join(gd, "dip", "final.npy"))
        e = np.array([v - final[i, j] for i, j, v in chk]) if chk else np.zeros(1)
        d = (tps1 - tps0)[:, COLS]
        vals = {(int(r["row"]), int(r["col"])): float(r["value"]) for r in leer(os.path.join(gd, "resultados_control.csv"))
                if r["status"] == "terminado"}
        ctl = [(i, j, vals[(i, j)]) for i, j in ((int(r["row"]), int(r["col"])) for r in leer(os.path.join(gd, "control.csv")))
               if (i, j) in vals]
        filas.append(dict(g=g, pseudo=len(ps), chequeados=len(chk),
                          real_menos_final_rms=round(float(np.sqrt(np.mean(e ** 2))), 3),
                          real_menos_final_max=round(float(np.abs(e).max()), 3),
                          n_err_01=int(np.sum(np.abs(e) > 0.1)),
                          cambio_mapa_max=round(float(np.abs(d).max()), 3),
                          pct_mapa_cambio_005=round(100 * float(np.mean(np.abs(d) > 0.05)), 1),
                          control_tps_pseudo=round(rms_control(tps0, ctl)[0], 4),
                          control_tps_reales=round(rms_control(tps1, ctl)[0], 4)))
        lp = np.array([P.to_log(st, i, j) for i, j, _ in chk]).reshape(-1, 2)
        for r, (img, t) in enumerate(((tps0, "con pseudo"), (tps1, "con reales"))):
            ax = axs[r, k]
            im = ax.imshow(img, extent=EXT, vmin=0, vmax=1, cmap="viridis", aspect="auto")
            ax.scatter(lp[:, 1], lp[:, 0], s=10, facecolor="none", edgecolor="r" if r == 0 else "w", lw=0.6)
            ax.set_title(("g = %+d · %s" % (g, t) if g else "g = 0 · %s" % t),
                         fontsize=9)
        ax = axs[2, k]
        imd = ax.imshow(tps1 - tps0, extent=EXT, vmin=-0.5, vmax=0.5, cmap="RdBu_r", aspect="auto")
        ax.set_title("Δ máx %.2f · %.0f %% > 0.05" % (filas[-1]["cambio_mapa_max"], filas[-1]["pct_mapa_cambio_005"]),
                     fontsize=9)
        for r in range(3):
            a = axs[r, k]
            a.set_xlim(LMIN, 2)
            a.set_xticks([-3, -1, 1])
            a.tick_params(labelsize=7)
            if k:
                a.set_yticklabels([])
    fig.colorbar(im, ax=axs[:2, -1], shrink=0.8, label="SoC máx")
    fig.colorbar(imd, ax=axs[2, -1], shrink=0.9, label="reales − pseudo")
    fig.suptitle("Pseudo (corridas cortadas a 8 h) contra las mismas corridas terminadas · TPS en los dos casos · "
                 "círculos = pseudo ya terminados", fontsize=12)
    fig.savefig(os.path.join(AQUI, "pseudo_antes_despues.png"), dpi=140)
    with open(os.path.join(AQUI, "pseudo_antes_despues.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    for r in filas:
        print(r)


if __name__ == "__main__":
    main()
