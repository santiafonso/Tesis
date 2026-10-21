"""Estado del crudo 64x64 de g=-4 con el KMC corregido (refresco de superficie + `- J1`) al 21/10,
contra el crudo viejo y el continuo (`grid64/final_lector/`). `res_p*.csv` salen de
`python -m autoexp.kmc_results` sobre una copia liviana (datos + estado) de las 4 partes en Serafin.

Uso: python autoexp/kmc/g-4/grid64_refresco/estado_2110/estado.py
"""
import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
VIEJO = os.path.join(AQUI, "..", "..", "grid64", "final_lector")
RES = 64
lx = np.linspace(2, -4, RES)       # filas: log Xi de 2 (arriba) a -4
le = np.linspace(-4, 2, RES)       # columnas: log l
CORTES = (-2.0, -1.0, 0.0)         # log l de las transectas


def main():
    old = np.load(os.path.join(VIEJO, "mapa_corregido.npy"))
    cont = np.load(os.path.join(VIEJO, "continuo.npy"))
    new = np.full((RES, RES), np.nan)
    cota = np.zeros((RES, RES), bool)
    for p in sorted(glob.glob(os.path.join(AQUI, "res_p*.csv"))):
        for r in csv.DictReader(open(p)):
            if r["status"] in ("terminado", "cota") and r["value"]:
                i, j = int(r["row"]), int(r["col"])
                new[i, j] = float(r["value"])
                cota[i, j] = r["status"] == "cota"
    term = np.isfinite(new) & ~cota
    cols = np.nonzero(np.isfinite(new).any(0))[0]
    x0 = le[cols[0]] - 0.05

    ext = [le[0], le[-1], lx[-1], lx[0]]
    kw = dict(extent=ext, aspect="auto", interpolation="nearest")
    cm = plt.get_cmap("viridis").copy()
    cm.set_bad("0.85")
    cmd = plt.get_cmap("RdBu_r").copy()
    cmd.set_bad("0.85")
    fig, axs = plt.subplots(2, 3, figsize=(18, 10), constrained_layout=True)

    def mapa(ax, m, titulo, cmap=cm, vmin=0, vmax=1, label="SoC max"):
        im = ax.imshow(np.ma.masked_invalid(m), cmap=cmap, vmin=vmin, vmax=vmax, **kw)
        ax.set_title(titulo)
        ax.set_xlabel("log l")
        ax.set_ylabel("log Xi")
        ax.set_xlim(x0, 2)
        fig.colorbar(im, ax=ax, label=label)
        return im

    mapa(axs[0, 0], cont, "Continuo (galpynostatic, g = -4)")
    mapa(axs[0, 1], old, "KMC viejo (con los dos errores)")
    mapa(axs[0, 2], np.where(term, new, np.nan),
         "KMC corregido: %d / %d terminados" % (term.sum(), term.sum() + cota.sum()))
    ii, jj = np.nonzero(cota)
    if len(ii):
        axs[0, 2].scatter(le[jj], lx[ii], c=new[ii, jj], cmap=cm, vmin=0, vmax=1, marker="^", s=60,
                          edgecolors="r", linewidths=1.2, label="en curso (SoC parcial)")
        axs[0, 2].legend(loc="lower right", fontsize=9)

    nz = term & ~((new < 0.01) & (cont < 0.01))
    dc = np.where(term, new - cont, np.nan)
    mapa(axs[1, 0], dc, "corregido - continuo  (RMS %.3f en %d no triviales)"
         % (np.sqrt(np.nanmean(dc[nz] ** 2)), nz.sum()), cmap=cmd, vmin=-1, vmax=1, label="diferencia de SoC")
    nzo = term & ~((new < 0.01) & (old < 0.01))
    do = np.where(term, new - old, np.nan)
    mapa(axs[1, 1], do, "corregido - viejo  (media %+.3f, RMS %.3f)"
         % (np.nanmean(do[nzo]), np.sqrt(np.nanmean(do[nzo] ** 2))), cmap=cmd, vmin=-1, vmax=1,
         label="diferencia de SoC")

    a = axs[1, 2]
    colores = ("#1b9e77", "#d95f02", "#7570b3")
    for c, l in zip(colores, CORTES):
        j = int(np.argmin(abs(le - l)))
        a.plot(lx, cont[:, j], color=c, ls="--", lw=1.5)
        a.plot(lx, old[:, j], color=c, ls=":", lw=1.5)
        t = term[:, j]
        a.plot(lx[t], new[t, j], color=c, lw=2, marker="o", ms=3, label="log l = %.2f" % le[j])
        for ax in axs.flat[:5]:
            ax.axvline(le[j], color=c, lw=1, ls=":")
    a.plot([], [], color="k", lw=2, label="KMC corregido")
    a.plot([], [], color="k", ls=":", label="KMC viejo")
    a.plot([], [], color="k", ls="--", label="continuo")
    a.set_xlabel("log Xi")
    a.set_ylabel("SoC max")
    a.set_ylim(-0.03, 1.05)
    a.set_title("Cortes a log l fijo")
    a.grid(alpha=0.3)
    a.legend(fontsize=9, loc="upper left")

    fig.suptitle("g = -4: crudo 64x64 con el KMC corregido, estado al 21/10 (%d de %d puntos terminados)"
                 % (term.sum(), term.sum() + cota.sum()), fontsize=14)
    out = os.path.join(AQUI, "estado.png")
    fig.savefig(out, dpi=130)
    print("terminados %d, en curso %d -> %s" % (term.sum(), cota.sum(), out))
    print("RMS vs continuo (no triviales): viejo %.3f, corregido %.3f"
          % (np.sqrt(((old - cont)[nz] ** 2).mean()), np.sqrt(((new - cont)[nz] ** 2).mean())))


if __name__ == "__main__":
    main()
