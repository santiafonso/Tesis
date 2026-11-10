"""Pseudo de los loops del KMC corregido (`autoexp/kmc_ef/g*/kmc.json["pseudo"]`: corridas cortadas por el tope de
8 h, cuyo valor se completó por monotonía en ℓ; el valor queda en el kmc.json) para correrlos hasta el final con checkpoint y después comparar
pseudo vs SoC real. Cada vez que se corre arma una tanda nueva solo con los pseudo que no estaban en las anteriores
(los g que todavía no arrancaron van sumando los suyos). Van primero los prioritarios (a <= 14 px de un cero medido o con
valor < 0.5: los que arman manchas en la reconstrucción), ordenados por distancia al cero medido.

Uso: python autoexp/kmc_ef_pseudo/armar.py <copia de autoexp/kmc_ef con g*/kmc.json>   -> tanda_XX.csv en esta carpeta
     (rsync -a --include='g*/' --include='kmc.json' --exclude='*' mendieta:Tesis-autoexp/autoexp/kmc_ef/ <copia>/)
Correr en Serafín ~/kmc/tandas/ef_pseudo_ckpt_XX/ con scripts/kmc_largo_relevo.sh (NREP=1, KMC_DIR=$HOME/kmc/ef).
"""
import csv
import glob
import os
import sys

from autoexp.kmc_planner import load, to_log

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    src = sys.argv[1]
    previas = sorted(glob.glob(os.path.join(AQUI, "tanda_*.csv")))
    ya = {(float(r["g"]), int(r["row"]), int(r["col"])) for f in previas for r in csv.DictReader(open(f))}
    filas = []
    for f in sorted(glob.glob(os.path.join(src, "g*", "kmc.json"))):
        st = load(f)
        g = float(st["g"])
        pseudo = set(map(tuple, st.get("pseudo", [])))
        # ceros medidos (zona debajo del acantilado): la distancia a ellos ordena la tanda, frontera primero
        ceros = [tuple(map(int, k.split(","))) for k, v in st["known"].items() if v < 0.05]
        ceros = [p for p in ceros if p not in pseudo]
        for i, j in sorted(pseudo):
            if (g, i, j) in ya:
                continue
            lx, le = to_log(st, i, j)
            d = min(((i - a) ** 2 + (j - b) ** 2) ** 0.5 for a, b in ceros) if ceros else 1e9
            # prioridad: cerca de un cero medido o con valor bajo (< 0.5: cortada temprano, pinta manchas en la meseta)
            prio = d <= 14 or st["known"]["%d,%d" % (i, j)] < 0.5
            filas.append([i, j, "%.6f" % lx, "%.6f" % le, "%.6g" % 10 ** lx, "%.6g" % 10 ** le, "%g" % g, (not prio, d)])
    if not filas:
        print("no hay pseudo nuevos")
        return
    filas.sort(key=lambda r: r[-1])
    n_front = sum(not r[-1][0] for r in filas)
    filas = [r[:-1] for r in filas]
    out = os.path.join(AQUI, "tanda_%02d.csv" % (len(previas) + 1))
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row", "col", "logxi", "logell", "xi", "ell", "g"])  # sin más columnas: kmc_largo.sh lee g al final
        w.writerows(filas)
    print("%d pseudo nuevos (%d g, %d prioritarios: <= 14 px de un cero medido o valor < 0.5, van primero) -> %s"
          % (len(filas), len({r[6] for r in filas}), n_front, out))


if __name__ == "__main__":
    main()
