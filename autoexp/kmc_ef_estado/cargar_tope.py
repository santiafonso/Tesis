"""Carga una tanda corrida con el binario con tope (kmc/tope/kmc_ckpt) en una copia de los estados reales.

Con tope, la corrida no termina por NaN al llegar al nominal: sigue hasta tocar el corte o hasta el tope de tiempo, y
`kmc.out` dice "fin por corte en el bin N" o "fin por tope". Por eso acá NO se usa el criterio del último bin de
`armar_reales.py` (un bin >= 198 es normal: hay cortes en 1.06 x nominal). Reglas:
  - "fin por corte" (rc=0)      -> medido con ese SoC (sale de pseudo si estaba ahí, o reemplaza al medido-cota).
  - cortado por tiempo (rc=124) -> sigue/queda como pseudo con max(valor actual, SoC alcanzado).

Uso: python -m autoexp.kmc_ef_estado.cargar_tope <reales base> <liviana de la tanda> <salida>
  -> <salida>/g<g>/ (copia de la base; kmc.json modificado y dip/ borrado solo en los g que cambian) + cambios.csv
"""
import csv
import glob
import os
import shutil
import sys

from autoexp import kmc_planner as P
from autoexp import kmc_results as R

base, liv, out = sys.argv[1:4]
if os.path.exists(out):
    sys.exit("ya existe %s" % out)
shutil.copytree(base, out)

por_g = {}
for d in sorted(glob.glob(os.path.join(liv, "runs", "*"))):
    r = R.read_run(d)
    kout = open(os.path.join(d, "kmc.out")).read()
    if r["status"] == "terminado" and "fin por corte" in kout:
        tipo = "medido"
    elif r["status"] in ("cortado", "en_curso"):
        tipo = "cota"
    else:
        sys.exit("estado raro en %s: %s" % (d, r["status"]))
    por_g.setdefault(int(float(r["g"])), []).append((r["row"], r["col"], float(r["value"]), tipo))

filas = []
for g, rs in sorted(por_g.items()):
    gd = os.path.join(out, "g%d" % g)
    st = P.load(os.path.join(gd, "kmc.json"))
    ps = {(int(p[0]), int(p[1])) for p in st["pseudo"]}
    for i, j, v, tipo in rs:
        antes = st["known_d"].get((i, j))
        era = "pseudo" if (i, j) in ps else "medido"
        if tipo == "medido":
            st["known_d"][(i, j)] = v
            st["pseudo"] = [p for p in st["pseudo"] if (int(p[0]), int(p[1])) != (i, j)]
        else:
            st["known_d"][(i, j)] = max(antes if antes is not None else 0.0, v)
            if era == "medido":
                st["pseudo"].append([i, j])
        filas.append({"g": g, "row": i, "col": j, "era": era, "antes": antes, "simulado": v, "queda": tipo,
                      "nuevo": st["known_d"][(i, j)]})
    st["nota_tope"] = "15/11: tanda con tope ef_pseudo_tope_01 cargada (%d puntos)" % len(rs)
    P.save(st, os.path.join(gd, "kmc.json"))
    if os.path.exists(os.path.join(gd, "dip")):
        shutil.rmtree(os.path.join(gd, "dip"))
    print("g=%+d: %d puntos (%d medidos, %d cota)" % (g, len(rs), sum(t == "medido" for *_, t in rs),
                                                    sum(t == "cota" for *_, t in rs)))

with open(os.path.join(out, "cambios.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
