"""Comparación de KMC − continuo entre dos g (pedido del usuario 2/11, g−8 vs g−7).

Arriba: KMC − continuo de cada g y cuánto cambia esa diferencia de un g al otro. Abajo, de dónde sale el cambio:
el acantilado (borde inferior del SoC > 0.05, log Ξ por columna de ℓ) y la caída en ℓ (log ℓ donde el SoC cruza 0.5
yendo a ℓ alto, por fila de Ξ), KMC y continuo de los dos g; y perfiles del SoC en ℓ a log Ξ fijo.

Uso: python autoexp/kmc_ef_estado/diff_g.py <copia de kmc_ef> g1 g2   (la copia necesita g<g>/dip/final.npy)
     -> autoexp/kmc_ef_estado/diff_g<g1>_g<g2>.png
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
EXT = (-4, 2, -4, 2)
CORTE = 0.05  # SoC debajo de esto = debajo del acantilado


def ejes(n):
    return np.linspace(2.0, -4.0, n), np.linspace(-4.0, 2.0, n)  # filas log Ξ (arriba = 2), columnas log ℓ


def acantilado(img):
    """log Ξ del borde inferior de la zona con SoC > CORTE, por columna (nan si la columna no tiene)."""
    lx, _ = ejes(img.shape[0])
    out = np.full(img.shape[1], np.nan)
    for j in range(img.shape[1]):
        i = np.nonzero(img[:, j] > CORTE)[0]
        if len(i):
            out[j] = lx[i.max()]
    return out


def caida(img, nivel=0.5):
    """log ℓ donde el SoC baja de `nivel` yendo a ℓ alto (último cruce), por fila (nan si no cruza)."""
    _, le = ejes(img.shape[0])
    out = np.full(img.shape[0], np.nan)
    for i in range(img.shape[0]):
        f = img[i]
        k = np.nonzero((f[:-1] >= nivel) & (f[1:] < nivel))[0]
        if len(k):
            k = k[-1]
            out[i] = le[k] + (f[k] - nivel) / (f[k] - f[k + 1]) * (le[k + 1] - le[k])
    return out


def main():
    kmc, g1, g2 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    gs = (g1, g2)
    fin = {g: np.load(os.path.join(kmc, "g%d" % g, "dip", "final.npy")) for g in gs}
    con = {g: load_truth("%.1f" % g) for g in gs}
    dif = {g: fin[g] - con[g] for g in gs}
    n = fin[g1].shape[0]
    lx, le = ejes(n)
    txt = {g: "g = %+d" % g for g in gs}
    col = {g1: "#3a6fb0", g2: "#d1495b"}

    fig = plt.figure(figsize=(20, 10.5))
    gsp = fig.add_gridspec(2, 4, hspace=0.38, wspace=0.32, left=0.04, right=0.98, top=0.9, bottom=0.07)

    for k, g in enumerate(gs):
        ax = fig.add_subplot(gsp[0, k])
        d = dif[g]
        im = ax.imshow(d, extent=EXT, cmap="RdBu_r", vmin=-0.5, vmax=0.5, aspect="auto")
        ax.set_title("KMC − continuo, %s\nRMS %.3f · rojo (> +0.1) %.0f %% · azul (< −0.1) %.0f %%"
                     % (txt[g], np.sqrt(np.mean(d ** 2)), 100 * np.mean(d > 0.1), 100 * np.mean(d < -0.1)), fontsize=10)
        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    ax = fig.add_subplot(gsp[0, 2])
    dd = dif[g2] - dif[g1]
    im = ax.imshow(dd, extent=EXT, cmap="PuOr_r", vmin=-0.3, vmax=0.3, aspect="auto")
    ax.set_title("cambio de la diferencia: (%s) − (%s)\nRMS %.3f · máx |Δ| %.2f" % (txt[g2], txt[g1],
                 np.sqrt(np.mean(dd ** 2)), np.abs(dd).max()), fontsize=10)
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    # de dónde sale: KMC vs continuo por separado
    ax = fig.add_subplot(gsp[0, 3])
    dk, dc = fin[g2] - fin[g1], con[g2] - con[g1]
    ax.axis("off")
    filas = [["", "RMS", "máx |Δ|"],
             ["KMC %s − KMC %s" % (txt[g2], txt[g1]), "%.3f" % np.sqrt(np.mean(dk ** 2)), "%.2f" % np.abs(dk).max()],
             ["continuo %s − %s" % (txt[g2], txt[g1]), "%.3f" % np.sqrt(np.mean(dc ** 2)), "%.2f" % np.abs(dc).max()],
             ["diferencia (izq.)", "%.3f" % np.sqrt(np.mean(dd ** 2)), "%.2f" % np.abs(dd).max()]]
    tb = ax.table(cellText=filas, loc="upper center", cellLoc="center", colWidths=[0.58, 0.2, 0.22])
    tb.auto_set_font_size(False)
    tb.set_fontsize(10)
    tb.scale(1, 1.8)
    ax.set_title("¿cuánto cambia cada mapa de un g al otro?", fontsize=10)

    # acantilado
    ax = fig.add_subplot(gsp[1, 0])
    for g in gs:
        ax.plot(le, acantilado(fin[g]), color=col[g], lw=2, label="KMC " + txt[g])
        ax.plot(le, acantilado(con[g]), color=col[g], lw=1.3, ls="--", label="continuo " + txt[g])
    ax.set_xlabel(r"log $\ell$")
    ax.set_ylabel(r"log $\Xi$ del acantilado")
    ax.set_title("acantilado (borde de SoC > %.2f)" % CORTE, fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    ax = fig.add_subplot(gsp[1, 1])
    for g in gs:
        s = acantilado(fin[g]) - acantilado(con[g])
        ax.plot(le, s, color=col[g], lw=2, label="%s: media %+.2f" % (txt[g], np.nanmean(s)))
    ax.axhline(0, color="0.5", lw=0.8)
    ax.set_xlabel(r"log $\ell$")
    ax.set_ylabel(r"corrimiento en log $\Xi$ (KMC − continuo)")
    ax.set_title("corrimiento del acantilado", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    # caída en ℓ
    ax = fig.add_subplot(gsp[1, 2])
    for g in gs:
        ck, cc = caida(fin[g]), caida(con[g])
        ax.plot(ck, lx, color=col[g], lw=2, label="KMC %s" % txt[g])
        ax.plot(cc, lx, color=col[g], lw=1.3, ls="--", label="continuo %s" % txt[g])
    ax.set_xlabel(r"log $\ell$ donde SoC = 0.5")
    ax.set_ylabel(r"log $\Xi$")
    ax.set_title("caída en ℓ (banda azul)", fontsize=10)
    ax.set_ylim(-4, 2)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    sh = {g: caida(fin[g]) - caida(con[g]) for g in gs}
    ax.text(0.02, 0.02, "\n".join("%s: KMC cae %.2f antes (mediana, log Ξ ≥ −1)" % (txt[g], -np.nanmedian(sh[g][lx >= -1]))
                                  for g in gs), transform=ax.transAxes, fontsize=8, va="bottom",
            bbox=dict(fc="w", ec="0.7"))
    # perfiles
    ax = fig.add_subplot(gsp[1, 3])
    for x0, ls in ((1.0, "-"), (-1.0, ":")):
        i = int(np.argmin(np.abs(lx - x0)))
        for g in gs:
            ax.plot(le, fin[g][i], color=col[g], lw=2, ls=ls, label="KMC %s, log Ξ = %+.0f" % (txt[g], x0))
            ax.plot(le, con[g][i], color=col[g], lw=1, ls=ls, alpha=0.45)
    ax.set_xlabel(r"log $\ell$")
    ax.set_ylabel("SoC máx")
    ax.set_title("perfiles en ℓ (gruesas = KMC, finas = continuo)", fontsize=10)
    ax.legend(fontsize=7.5)
    ax.grid(alpha=0.3)

    fig.suptitle("KMC − continuo: %s vs %s (finales TPS+DIP con el KMC corregido)" % (txt[g1], txt[g2]), fontsize=14)
    out = os.path.join(AQUI, "diff_g%d_g%d.png" % gs)
    fig.savefig(out, dpi=120)
    for g in gs:
        s = acantilado(fin[g]) - acantilado(con[g])
        print("%s: RMS dif %.3f | acantilado corrido %+.2f en log Xi | caida en l %.2f antes (log Xi >= -1)"
              % (txt[g], np.sqrt(np.mean(dif[g] ** 2)), np.nanmean(s), -np.nanmedian(sh[g][lx >= -1])))
    print(out)


if __name__ == "__main__":
    main()
