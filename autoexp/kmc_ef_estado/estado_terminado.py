"""Todo lo terminado con el KMC corregido en una imagen: arriba los 13 mapas finales (`diapo_mapas.png`), abajo el crudo
64x64 de g=-4 (`crudo_actual_l-3.png`) y el corrimiento de la frontera vs g (`diapo_corrimiento.png`), más una tabla con
el control por g (`diapo_resumen.csv`). Solo compone figuras ya hechas: correr antes finales_diapo.py y crudo_actual.py.
Uso: python autoexp/kmc_ef_estado/estado_terminado.py [nota]   -> autoexp/kmc_ef_estado/estado_terminado.png
"""
import csv
import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.image as mpimg  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    nota = sys.argv[1] if len(sys.argv) > 1 else ""
    mapas, crudo, corr = (mpimg.imread(os.path.join(AQUI, f)) for f in
                          ("diapo_mapas.png", "crudo_actual_l-3.png", "diapo_corrimiento.png"))
    res = list(csv.DictReader(open(os.path.join(AQUI, "diapo_resumen.csv"))))

    # Grilla en pulgadas a partir de la proporción de cada imagen (sin bandas blancas):
    # fila 1 = mapas a todo el ancho; fila 2 = crudo | (corrimiento arriba, tabla abajo)
    asp = lambda im: im.shape[1] / im.shape[0]  # noqa: E731
    W, tit, gap = 22.0, 0.55, 0.15
    h1 = W / asp(mapas)
    wc = 13.2
    h2 = wc / asp(crudo)
    wr = W - wc - gap
    hc = wr / asp(corr)
    H = tit + h1 + gap + h2
    fig = plt.figure(figsize=(W, H))
    box = lambda x, y, w, h: fig.add_axes((x / W, 1 - (y + h) / H, w / W, h / H))  # noqa: E731  (y desde arriba)
    for ax, img in ((box(0, tit, W, h1), mapas), (box(0, tit + h1 + gap, wc, h2), crudo),
                    (box(wc + gap, tit + h1 + gap, wr, hc), corr)):
        ax.imshow(img)
        ax.axis("off")

    ax = box(wc + gap + 0.6, tit + h1 + gap + hc + 0.55, wr - 1.2, h2 - hc - 0.6)
    ax.axis("off")
    filas = [[("%+d" % int(r["g"])) if int(r["g"]) else "0", r["medidos"], r["pseudo"], "%.3f" % float(r["control_rms"]),
              "%.1f" % float(r["control_db"])] for r in res]
    t = ax.table(cellText=filas, colLabels=["g", "medidos", "pseudo", "RMS control", "dB"], loc="upper center",
                 cellLoc="center", bbox=(0, 0, 1, 1))
    t.auto_set_font_size(False)
    t.set_fontsize(10.5)
    for (i, j), c in t.get_celld().items():
        c.set_edgecolor("#bbbbbb")
        if i == 0:
            c.set_facecolor("#e8e8e8")
            c.set_text_props(weight="bold")
        elif float(filas[i - 1][4]) < 30:
            c.set_facecolor("#fde2e2")
    ax.set_title("Control por g (puntos KMC no usados en la reconstrucción) — rojo: < 30 dB", fontsize=11)

    fig.suptitle("KMC corregido: lo terminado al %s%s" % (time.strftime("%d/%m"), (" — " + nota) if nota else ""),
                 fontsize=17, y=1 - 0.12 / H)
    out = os.path.join(AQUI, "estado_terminado.png")
    fig.savefig(out, dpi=110)
    print(out)


if __name__ == "__main__":
    main()
