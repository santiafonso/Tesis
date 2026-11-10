#!/usr/bin/env python
# coding: utf-8
"""Genera presentacion10_04_11.pptx: avance para Maxi, solo imágenes + resumen de lo simulado.
Mismo estilo que la 5, 6 y 7 (título azul, texto gris).

Figuras en fig/ (copias de autoexp/kmc_ef_estado/, KMC corregido, recortadas a log ℓ >= -3):
diapo_{mapas,diferencias,corrimiento}.png, diapo_resumen.csv, pseudo_antes_despues.png y los paneles de g = -4
(g4_continuo_vs_kmc.py -> g4_paneles/).

Uso (desde ~/Tesis-autoexp):
    ./venv/bin/python presentaciones/presentacion10_04_11/make_presentacion10_04_11.py
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "presentaciones", "explicacion_autoexp"))
sys.path.insert(0, os.path.join(REPO, "presentaciones", "presentacion5_05_10"))

from pptx import Presentation  # noqa: E402
from pptx.util import Inches  # noqa: E402

import make_presentacion5_05_10 as P5  # noqa: E402  (estilo de reunión: título azul, texto gris)

M = P5.M
FIG = os.path.join(HERE, "fig")
OUT = os.path.join(HERE, "presentacion10_04_11.pptx")


def f(name):
    return os.path.join(FIG, name)


def s_portada(prs):
    s = M.new_slide(prs)
    P5._text(s, 0.7, 2.2, 12.0, 2.0, ["Diagrama de fases con KMC corregido: avance"], size=36, color=P5.TBLUE)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.bold = True
    P5._text(s, 0.7, 4.0, 12.0, 1.5, ["13 valores de g (−8 a +4)  ·  4/11/2026  ·  Santiago Afonso"], size=19,
             color=P5.TGREY)


def s_simulado(prs):
    s = M.new_slide(prs)
    M.title(s, "Qué se simuló", sub="todo con el KMC corregido (refresco de superficie + − J1) y log ℓ ≥ −3")
    P5.tabla(s, 0.6, 1.6, 12.1, ["simulación", "corridas", "estado"], [
        ["Reconstrucción de los 13 g (96 puntos por g)", "1248 puntos: 945 medidos + 303 pseudo", "terminado"],
        ["Control: puntos no usados para reconstruir (32 por g)", "416", "385 listas (31 cortadas a 8 h)"],
        ["Crudo 64×64 de g = −4 (un punto por píxel)", "3456", "3378 listas (98 %)"],
        ["Pseudo corridos hasta el final (checkpoint)", "185", "170 listas"]],
        col_w=[5.6, 3.4, 3.1], font=14)
    for c in range(3):  # tabla() resalta la última fila
        s.shapes[-1].table.cell(4, c).text_frame.paragraphs[0].font.bold = False
    M.text(s, 0.6, 5.3, 12.1, 1.5, [
        [("Faltan: ", {"bold": True}), ("78 del crudo de g = −4 y 197 pseudo en los 13 mapas.", {})]], size=15)
    M.notes(s, """
Pseudo = corrida cortada por el tope de 8 h; entra como cota (vale al menos esto) y se completa por monotonía en ℓ.
Los 170 pseudo terminados: 105 pasaron a medidos; 65 terminaron por NaN sin tocar el corte (error 2) y siguen como cota.
Antes del arreglo se había corrido lo mismo con el binario viejo (13 g, crudo 64×64 completo, 230 transectas): reemplazado.
""")


PSEUDO = [  # g, pseudo (cortados a 8 h), terminados con checkpoint, -> medidos, -> siguen cota (fin por límite), en el mapa
    (-8, 10, 2, 0, 2, "—"), (-7, 19, 4, 0, 4, "—"), (-6, 23, 9, 0, 9, "—"), (-5, 30, 11, 3, 8, "sí"),
    (-4, 23, 10, 4, 6, "sí"), (-3, 31, 14, 6, 8, "sí"), (-2, 46, 23, 14, 9, "sí"), (-1, 41, 17, 10, 7, "sí"),
    (0, 24, 13, 8, 5, "sí"), (1, 30, 17, 13, 4, "sí"), (2, 27, 13, 11, 2, "no (cambia ≤ 0.04)"),
    (3, 39, 18, 17, 1, "no (cambia ≤ 0.04)"), (4, 37, 19, 19, 0, "sí")]


def s_pseudo_g(prs):
    s = M.new_slide(prs)
    M.title(s, "Pseudo terminados por g", sub="corridas cortadas a 8 h, vueltas a correr con checkpoint hasta el final")
    rows = [["%+d" % g if g else "0", p, t, med, cota, mapa] for g, p, t, med, cota, mapa in PSEUDO]
    rows.append(["total", sum(r[1] for r in PSEUDO), sum(r[2] for r in PSEUDO), sum(r[3] for r in PSEUDO),
                 sum(r[4] for r in PSEUDO), ""])
    P5.tabla(s, 0.6, 1.55, 12.1, ["g", "pseudo", "terminados", "→ medidos", "→ siguen cota", "cargados en el mapa"],
             rows, col_w=[1.2, 1.8, 2.0, 2.0, 2.3, 2.8], font=12)
    t = s.shapes[-1]
    for r in t.table.rows:
        r.height = Inches(0.35)
    t.height = Inches(0.35 * len(t.table.rows))
    M.text(s, 0.6, 7.0, 12.1, 0.4, ["Siguen cota = terminaron por el límite del arreglo sin tocar el corte (fin por NaN). "
                                    "De los 380: 15 corriendo, 105 sin mandar (meseta), 90 en log ℓ < −3."], size=11)
    M.notes(s, """
"Cargados en el mapa": los mapas de la filmina siguiente ya los tienen. g −8 a −6: todos terminaron por el límite
(siguen siendo cota, solo sube el valor si dio más). g +2 y +3: el mapa cambiaba ≤ 0.04, quedó el original.
""")


def s_mapas(prs):
    s = M.new_slide(prs)
    M.title(s, "Los 13 g reconstruidos", sub="TPS + DIP con 96 puntos de KMC por g")
    M.image(s, f("diapo_mapas.png"), 0.3, 1.55, w=12.7, h=5.8)
    M.notes(s, "Blancos: medidos · rojos: pseudo · triángulos: control (no usado). RMS del control en el título.")


def s_control(prs):
    R = list(csv.DictReader(open(f("diapo_resumen.csv"))))
    s = M.new_slide(prs)
    M.title(s, "Error de la reconstrucción", sub="RMS contra los puntos de control (KMC en puntos no usados)")
    g = ["%+d" % int(r["g"]) if int(r["g"]) else "0" for r in R]
    rows = [["RMS"] + ["%.3f" % float(r["control_rms"]) for r in R],
            ["dB"] + ["%.0f" % float(r["control_db"]) for r in R],
            ["n control"] + [r["control_n"] for r in R]]
    P5.tabla(s, 0.4, 2.2, 12.5, ["g"] + g, rows, col_w=[1.4] + [11.1 / 13] * 13, font=14)
    t = s.shapes[-1].table
    for c in range(14):
        t.cell(len(rows), c).text_frame.paragraphs[0].font.bold = False
    M.text(s, 0.4, 4.3, 12.5, 0.6, ["n control < 32: corridas de control cortadas a 8 h (31 de 416), "
                                    "quedan afuera del RMS."], size=13)
    M.notes(s, "Control: 32 puntos por g, 3/4 en el frente y donde el KMC se aparta del continuo, 1/4 al azar. "
               "n < 32 = corridas de control que no terminaron (quedan afuera).")


def s_diferencias(prs):
    s = M.new_slide(prs)
    M.title(s, "KMC − continuo", sub="mapa reconstruido menos galpynostatic, mismo g")
    M.image(s, f("diapo_diferencias.png"), 0.3, 1.55, w=12.7, h=5.8)


def s_corrimiento(prs):
    s = M.new_slide(prs)
    M.title(s, "Corrimiento de la frontera con g", sub="KMC − continuo, medido en los 13 mapas")
    M.image(s, f("diapo_corrimiento.png"), 0.6, 1.6, w=12.1, h=5.6)


def tres(prs, titulo, sub, pngs):
    s = M.new_slide(prs)
    M.title(s, titulo, sub=sub)
    w = 12.6 / len(pngs) if len(pngs) == 3 else 5.2
    x0 = 0.35 if len(pngs) == 3 else (13.333 - 2 * w - 0.4) / 2
    for k, p in enumerate(pngs):
        M.image(s, f(p), x0 + k * (w + (0.0 if len(pngs) == 3 else 0.4)), 1.7, w=w, h=5.5)


def s_g4(prs):
    tres(prs, "g = −4 · continuo", "crudo (denso) · reconstruido con 96 puntos · diferencia",
         ["continuo_crudo.png", "continuo_reconstruido.png", "continuo_rec_menos_crudo.png"])
    tres(prs, "g = −4 · KMC", "crudo 64×64 (gris: corriendo) · reconstruido con 96 puntos · diferencia",
         ["kmc_crudo.png", "kmc_reconstruido.png", "kmc_rec_menos_crudo.png"])
    tres(prs, "g = −4 · KMC − continuo", "con los crudos · con las reconstrucciones",
         ["kmc_menos_continuo_crudo.png", "kmc_menos_continuo_rec.png"])


def s_pseudo(prs):
    s = M.new_slide(prs)
    M.title(s, "Pseudo vs. las mismas corridas terminadas",
            sub="arriba con pseudo · medio con las terminadas · abajo la diferencia")
    M.image(s, f("pseudo_antes_despues.png"), 0.3, 1.6, w=12.7, h=5.7)


def main():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(M.SW), Inches(M.SH)
    s_portada(prs)
    s_simulado(prs)
    s_pseudo_g(prs)
    s_mapas(prs)
    s_control(prs)
    s_diferencias(prs)
    s_corrimiento(prs)
    s_g4(prs)
    s_pseudo(prs)
    # No pisar ediciones a mano: si el .pptx no es el que generó este script la última vez (md5 en .generado),
    # se escribe una copia aparte y el editado queda intacto.
    import hashlib
    stamp = os.path.join(HERE, ".generado")
    out = OUT
    if os.path.exists(OUT):
        actual = hashlib.md5(open(OUT, "rb").read()).hexdigest()
        previo = open(stamp).read().strip() if os.path.exists(stamp) else None
        if actual != previo:
            out = OUT.replace(".pptx", "_generada.pptx")
            print("OJO: %s fue editada a mano; no la piso, escribo %s" % (os.path.basename(OUT), os.path.basename(out)))
    prs.save(out)
    if out == OUT:
        open(stamp, "w").write(hashlib.md5(open(OUT, "rb").read()).hexdigest())
    print("->", out, "(%d filminas)" % len(prs.slides))


if __name__ == "__main__":
    main()
