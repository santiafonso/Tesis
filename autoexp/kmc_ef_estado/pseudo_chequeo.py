"""Chequeo de los pseudo por g: el valor que usó la reconstrucción (cortado a 8 h, monotonía en l) contra el real (la
misma corrida terminada con checkpoint, tandas `ef_pseudo_ckpt_*`), y cuánto cambia el mapa si se usan los reales.

Por g (una fila): final TPS+DIP actual con los pseudo coloreados por real - pseudo | TPS con los reales | TPS con los
reales - TPS con los pseudo | real vs pseudo. Arriba de cada fila, el control (puntos KMC no usados) de las tres versiones.

Uso: python autoexp/kmc_ef_estado/pseudo_chequeo.py <copia de kmc_ef> <copia liviana de las tandas> g [g ...]
     La copia de kmc_ef necesita, por g, kmc.json, dip/final.npy, control.csv y resultados_control.csv;
     la liviana, `ef_pseudo_ckpt_*/res.csv` (de kmc_results).   -> autoexp/kmc_ef_estado/pseudo_chequeo.png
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

from autoexp import kmc_planner as P  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
EXT = (-4, 2, -4, 2)


def leer(p):
    with open(p) as f:
        return list(csv.DictReader(f))


def reales(liviana):
    """(g, row, col) -> SoC final de los pseudo terminados. Descarta > 1 (filas basura del fin por NaN)."""
    out = {}
    for p in sorted(glob.glob(os.path.join(liviana, "ef_pseudo_ckpt_*", "res.csv"))):
        for r in leer(p):
            v = float(r["value"])
            if r["status"] == "terminado" and 0 <= v <= 1:
                out[(float(r["g"]), int(r["row"]), int(r["col"]))] = v
    return out


def rms_control(img, ctl):
    d = np.array([img[i, j] - v for i, j, v in ctl])
    return float(np.sqrt(np.mean(d ** 2))), float(np.max(np.abs(d)))


def main():
    kmc, liviana, gs = sys.argv[1], sys.argv[2], [float(x) for x in sys.argv[3:]]
    real = reales(liviana)
    fig, axs = plt.subplots(len(gs), 4, figsize=(19, 4.6 * len(gs) + 0.8), squeeze=False,
                            gridspec_kw={"width_ratios": [1, 1, 1, 0.9]})
    for k, g in enumerate(gs):
        gd = os.path.join(kmc, "g%d" % g)
        st = P.load(os.path.join(gd, "kmc.json"))
        ps = P.st_pseudo(st)
        chk = [(i, j, st["known_d"][(i, j)], real[(g, i, j)]) for i, j in sorted(ps) if (g, i, j) in real]
        st2 = P.load(os.path.join(gd, "kmc.json"))
        for i, j, _, v in chk:
            st2["known_d"][(i, j)] = v
        st2["pseudo"] = [p for p in st2["pseudo"] if (g, int(p[0]), int(p[1])) not in real]
        tps0, _ = P.reconstruct(st)
        tps1, _ = P.reconstruct(st2)
        final = np.load(os.path.join(gd, "dip", "final.npy"))
        vals = {(int(r["row"]), int(r["col"])): float(r["value"]) for r in leer(os.path.join(gd, "resultados_control.csv"))
                if r["status"] == "terminado"}
        ctl = [(i, j, vals[(i, j)]) for i, j in ((int(r["row"]), int(r["col"])) for r in leer(os.path.join(gd, "control.csv")))
               if (i, j) in vals]
        c_fin, c0, c1 = rms_control(final, ctl), rms_control(tps0, ctl), rms_control(tps1, ctl)
        lp = np.array([P.to_log(st, i, j) for i, j, _, _ in chk]).reshape(-1, 2)
        err = np.array([v - p for _, _, p, v in chk])

        ax = axs[k, 0]
        ax.imshow(final, extent=EXT, vmin=0, vmax=1, cmap="viridis", aspect="auto")
        sc = ax.scatter(lp[:, 1], lp[:, 0], c=err, cmap="RdBu_r", vmin=-0.5, vmax=0.5, s=46, edgecolor="k", lw=0.7)
        ax.set_title("final actual (TPS+DIP) · control RMS %.3f\npuntos: real − pseudo (%d de %d pseudo chequeados)"
                     % (c_fin[0], len(chk), len(ps)), fontsize=10)
        plt.colorbar(sc, ax=ax, fraction=0.046, pad=0.03).set_label("real − pseudo")
        ax = axs[k, 1]
        im = ax.imshow(tps1, extent=EXT, vmin=0, vmax=1, cmap="viridis", aspect="auto")
        ax.scatter(lp[:, 1], lp[:, 0], s=14, facecolor="none", edgecolor="w", lw=0.8)
        ax.set_title("TPS con los valores reales · control RMS %.3f\n(TPS con los pseudo: %.3f)" % (c1[0], c0[0]),
                     fontsize=10)
        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03).set_label("SoC máx")
        ax = axs[k, 2]
        d = tps1 - tps0
        im = ax.imshow(d, extent=EXT, vmin=-0.3, vmax=0.3, cmap="RdBu_r", aspect="auto")
        ax.scatter(lp[:, 1], lp[:, 0], s=14, facecolor="none", edgecolor="k", lw=0.6)
        ax.set_title("cambio del mapa (TPS reales − TPS pseudo)\nmáx |Δ| %.2f, %.1f %% del mapa con |Δ| > 0.05"
                     % (np.abs(d).max(), 100 * np.mean(np.abs(d) > 0.05)), fontsize=10)
        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03).set_label("Δ SoC")
        for a in axs[k, :3]:
            a.set_xlabel(r"log $\ell$")
            a.set_ylabel(r"log $\Xi$")
        ax = axs[k, 3]
        pv = np.array([p for _, _, p, _ in chk])
        rv = np.array([v for _, _, _, v in chk])
        ax.plot([0, 1], [0, 1], color="0.6", lw=1, ls="--")
        ax.scatter(pv, rv, c=lp[:, 1], cmap="plasma", s=36, edgecolor="k", lw=0.5)
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.02)
        ax.set_aspect("equal")
        ax.set_xlabel("pseudo (lo que usó la reconstrucción)")
        ax.set_ylabel("real (corrida terminada)")
        ax.set_title("g = %+d · RMS %.3f, máx %.2f\nrojo/amarillo = log ℓ más alto" % (g, np.sqrt(np.mean(err ** 2)),
                     np.abs(err).max()), fontsize=10)
        print("g=%+d: %d/%d pseudo chequeados, real-pseudo RMS %.3f max %.3f media %+.3f | control RMS final %.4f, "
              "TPS pseudo %.4f, TPS reales %.4f" % (g, len(chk), len(ps), np.sqrt(np.mean(err ** 2)), np.abs(err).max(),
                                                     err.mean(), c_fin[0], c0[0], c1[0]))
    fig.suptitle("Chequeo de los pseudo: valor usado vs corrida terminada (estado al %s)" % time.strftime("%d/%m %H:%M"),
                 fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = os.path.join(AQUI, "pseudo_chequeo.png")
    fig.savefig(out, dpi=120)
    print(out)


if __name__ == "__main__":
    main()
