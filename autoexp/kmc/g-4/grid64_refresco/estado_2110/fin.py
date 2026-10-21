"""Cómo terminó cada corrida del crudo corregido: por corte, sin filas (corte al inicio, SoC 0) o al tiempo
nominal (200 intervalos sin tocar el corte -> fin por NaN, error 2). Escribe `fin_nominal.csv` para `crudo.py`.

Uso: python autoexp/kmc/g-4/grid64_refresco/estado_2110/fin.py <copia liviana con p1..p4/runs/>
"""
import collections
import csv
import glob
import os
import re
import sys

from autoexp.kmc_results import read_datos

AQUI = os.path.dirname(os.path.abspath(__file__))
NBINS = 200


def main():
    cnt = collections.Counter()
    nom = []
    for d in sorted(glob.glob(os.path.join(sys.argv[1], "p*", "runs", "*"))):
        est = open(os.path.join(d, "estado.txt")).read().split()[0]
        if est != "rc=0":
            cnt[est] += 1
            continue
        f = glob.glob(os.path.join(d, "datos-*.dat"))
        raw = [l for l in open(f[0]).read().split("\n")[1:] if l.strip()] if f else []
        rows = read_datos(f[0]) if f else []
        if not rows:
            cnt["sin filas (corte al inicio, SoC 0)"] += 1
        elif len(rows) >= NBINS or len(raw) > len(rows):
            cnt["tiempo nominal (fin por NaN)"] += 1
            i, j = map(int, re.search(r"r(\d+)_c(\d+)", d).groups())
            nom.append({"row": i, "col": j, "soc": rows[-1][0], "E": rows[-1][1]})
        else:
            cnt["corte"] += 1
    with open(os.path.join(AQUI, "fin_nominal.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, ["row", "col", "soc", "E"])
        w.writeheader()
        w.writerows(nom)
    for k, v in cnt.most_common():
        print("%5d  %s" % (v, k))


if __name__ == "__main__":
    main()
