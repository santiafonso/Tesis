"""KMC vs continuo con la referencia de potencial igualada (hallazgo C1 de la revisión del 11/11).

El KMC (E0 = 0, energía de sitio n·J1, J1 = g kT/6) tiene la media carga en E = −g·kT/2; galpynostatic centra la
isoterma de Frumkin en 0 V para cualquier g. Con el mismo corte, la ventana de potencial difiere 12,84 mV·g.
Los continuos de results/phase_diagram_g_vref/ se generaron con VCUT = −0,149 + 0,0128399·g (corte del KMC
pasado a la referencia del continuo; job Mendieta 1186945, misma grilla 128×128 y solver que los de siempre).

Compara KMC − continuo con el corte de siempre (−0,15 V, results/phase_diagram_g/) y con el equivalente, con las
mismas medidas que finales_diapo.py (acantilado, caída en ℓ, RMS en log ℓ >= −3) + puntos de control + crudo g=−4.

Uso: python autoexp/kmc_ef_estado/comparar_vref.py [copia de kmc_ef] [dir del continuo nuevo]
     (default: finales_0911_reales/ y results/phase_diagram_g_vref/)
  -> vref_resumen.csv, vref_corrimiento.png, vref_diferencias.png
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

REPO = "/home/santiafonso/Tesis-autoexp"
sys.path.insert(0, REPO)
from autoexp.kmc_ef_estado import megaimagen as M  # noqa: E402
from autoexp.kmc_ef_estado.diff_g import acantilado, caida  # noqa: E402
from autoexp.oracle import load_truth  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
M.LIV = os.path.join(AQUI, "liviana_0911")  # megaimagen lee sys.argv al importarse: fijar el crudo a mano
KMC =sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "finales_0911_reales")
NUEVO = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "results", "phase_diagram_g_vref")
SUF = os.environ.get("SUF", "")  # sufijo de salida (para pruebas)
LMIN = -3.0
GS = list(range(-8, 5))
LX = np.linspace(2.0, -4.0, 128)
LE = np.linspace(-4.0, 2.0, 128)
COLS = LE >= LMIN - 1e-9
SEL_AC = COLS & (LE <= 0)              # acantilado: columnas donde existe (igual que finales_diapo)
ROWS_CA = (LX >= -0.5) & (LX <= 1.3)   # caída en ℓ: filas arriba del acantilado, debajo de la franja de Ξ alto
KT2 = 0.0128399


def continuo(g, nuevo):
    if not nuevo:
        return load_truth("%.1f" % g)
    return np.asarray(Image.open(os.path.join(NUEVO, "g%.1f" % g, "sim_128.png")).convert("L"), float) / 255.0


def control(g):
    """(filas, cols, valor, tipo) de los controles terminados en log ℓ >= −3; tipo 'u' uniforme, 'c' crítico."""
    gd = os.path.join(KMC, "g%d" % g)
    vals = {(int(r["row"]), int(r["col"])): float(r["value"])
            for r in csv.DictReader(open(os.path.join(gd, "resultados_control.csv"))) if r["status"] == "terminado"}
    import json
    tipos = json.load(open(os.path.join(gd, "control_tipos.json")))
    uni = {tuple(p) for p in tipos.get("uniforme", [])}
    out = [(k[0], k[1], v, "u" if k in uni else "c") for k, v in vals.items() if LE[k[1]] >= LMIN - 0.06]
    return out


def medidas(fin, con, ctrl):
    rms = lambda a: float(np.sqrt(np.mean(np.square(a))))  # noqa: E731
    d = {}
    d["rms_mapa"] = rms((fin - con)[:, COLS])
    d["corr_acantilado"] = float(np.nanmedian((acantilado(fin) - acantilado(con))[SEL_AC]))
    d["corr_caida"] = float(np.nanmedian((caida(fin) - caida(con))[ROWS_CA]))
    for t, nom in (("u", "uniforme"), (None, "todos")):
        pts = [p for p in ctrl if t is None or p[3] == t]
        if pts:
            r, c, v = (np.array([p[i] for p in pts]) for i in range(3))
            d["control_%s_cont" % nom] = rms(con[r.astype(int), c.astype(int)] - v)
            d["control_%s_rec" % nom] = rms(fin[r.astype(int), c.astype(int)] - v)
            d["control_%s_n" % nom] = len(pts)
    return d


def denso(fin, con):
    """RMS contra el crudo 64×64 de g=−4 (log ℓ >= −3, sin las celdas basura con SoC > 1)."""
    m = M.crudo()
    idx = np.rint(np.arange(64) * 127 / 63).astype(int)
    ok = np.isfinite(m) & (m <= 1.0)
    return (float(np.sqrt(np.mean((con[idx][:, idx] - m)[ok] ** 2))),
            float(np.sqrt(np.mean((fin[idx][:, idx] - m)[ok] ** 2))), int(ok.sum()))


def main():
    filas, difs = [], {}
    for g in GS:
        fin = np.load(os.path.join(KMC, "g%d" % g, "dip", "final.npy"))
        ctrl = control(g)
        fila = dict(g=g, vcut_nuevo=round(-0.149 + KT2 * g, 4))
        for tag, nuevo in (("viejo", False), ("nuevo", True)):
            con = continuo(g, nuevo)
            difs[(g, tag)] = fin - con
            for k, v in medidas(fin, con, ctrl).items():
                if k.endswith(("_rec", "_n")):
                    fila[k] = v if isinstance(v, int) else round(v, 4)  # no dependen del continuo
                else:
                    fila["%s_%s" % (k, tag)] = round(v, 4)
            if g == -4:
                dc, dr, n = denso(fin, con)
                fila["denso_cont_%s" % tag] = round(dc, 4)
                fila["denso_rec"] = round(dr, 4)
                fila["denso_n"] = n
        filas.append(fila)
        print({k: fila[k] for k in fila if "control" not in k})

    claves = []
    for f in filas:
        claves += [k for k in f if k not in claves]
    with open(os.path.join(AQUI, "vref_resumen%s.csv" % SUF), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=claves)
        w.writeheader()
        w.writerows(filas)

    # --- figura 1: corrimiento y RMS vs g, corte de siempre vs corte equivalente ---
    g = np.array(GS, float)
    col = dict(viejo="#9e9e9e", nuevo="#1f77b4")
    lab = dict(viejo="continuo con corte −0,15 V (como hasta ahora)",
               nuevo="continuo con el corte del KMC en su referencia")
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.6), constrained_layout=True)
    for tag in ("viejo", "nuevo"):
        ac = np.array([f["corr_acantilado_%s" % tag] for f in filas])
        ca = np.array([f["corr_caida_%s" % tag] for f in filas])
        rm = np.array([f["rms_mapa_%s" % tag] for f in filas])
        p = np.polyfit(g, ac, 1)
        axs[0].plot(g, ac, "o-", c=col[tag], label="%s\najuste %.3f·g %+.2f" % (lab[tag], p[0], p[1]))
        axs[1].plot(g, ca, "o-", c=col[tag], label=lab[tag])
        axs[2].plot(g, rm, "o-", c=col[tag], label=lab[tag])
    axs[0].set(ylabel="Δ log Ξ (KMC − continuo)", title="acantilado (borde de SoC > 0,05)")
    axs[1].set(ylabel="Δ log ℓ (KMC − continuo)", title="caída en ℓ (SoC = 0,5)")
    axs[2].set(ylabel="RMS KMC − continuo (SoC)", title="diferencia en todo el mapa (log ℓ ≥ −3)")
    for a in axs:
        a.axhline(0, c="k", lw=0.6)
        a.set_xticks(GS)
        a.set_xlabel("g")
        a.grid(alpha=0.3)
    axs[0].legend(frameon=False, fontsize=8.5, loc="upper left")
    axs[2].legend(frameon=False, fontsize=8.5, loc="upper right")
    fig.savefig(os.path.join(AQUI, "vref_corrimiento%s.png" % SUF), dpi=150)
    plt.close(fig)

    # --- figura 2: mapas KMC − continuo, arriba corte de siempre, abajo corte equivalente ---
    fig, axs = plt.subplots(2, 13, figsize=(26, 5.2), constrained_layout=True)
    for k, gg in enumerate(GS):
        for r, tag in enumerate(("viejo", "nuevo")):
            ax = axs[r, k]
            im = ax.imshow(difs[(gg, tag)], extent=M.EXT, aspect="auto", cmap="RdBu_r", vmin=-0.5, vmax=0.5,
                           interpolation="nearest")
            ax.set_xlim(LMIN, 2)
            ax.set_xticks([-2, 0, 2] if r == 1 else [])
            ax.set_yticks([-4, -2, 0, 2] if k == 0 else [])
            ax.tick_params(labelsize=7)
            if r == 0:
                ax.set_title(M.gtxt(gg), fontsize=11)
            if k == 0:
                ax.set_ylabel(("corte −0,15 V" if r == 0 else "corte equivalente") + "\nlog Ξ", fontsize=10)
    fig.colorbar(im, ax=axs, shrink=0.85, label="KMC − continuo (SoC)")
    fig.savefig(os.path.join(AQUI, "vref_diferencias%s.png" % SUF), dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    main()
