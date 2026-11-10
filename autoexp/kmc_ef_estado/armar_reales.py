"""Copia de los estados de kmc_ef con los pseudo ya terminados (tandas ef_pseudo_ckpt_*) en lugar del valor cortado a 8 h,
para rehacer TPS + DIP sin tocar los kmc.json originales de los loops.

Una corrida con rc=0 cuenta como medida solo si tocó el corte antes del tiempo nominal. Criterio (9/11, reemplaza al de
la E de la última fila, que estaba mal: el último bin muchas veces no se imprime y la E impresa queda arriba del corte
aunque la corrida cortó): `GrabaDif` escribe `TiempoMedio` = (k + 0.5)·paso, paso = nominal / 200, así que el índice del
último bin impreso es k = t_última / paso − 0.5. k >= K_COTA (198) = llegó al nominal sin tocar el corte (fin por NaN) ->
su SoC es una cota; K_DUDOSO <= k < K_COTA = dudoso, se trata igual que cota. Las cotas quedan como pseudo con valor
max(pseudo, SoC alcanzado). 3/11 con el criterio viejo: 65 de 170 cotas; 8/11 con el nuevo: 18 cota + 4 dudosas (k = 197) de 185.

Uso: python -m autoexp.kmc_ef_estado.armar_reales <copia de kmc_ef> <liviana> <salida> g [g ...]
  -> <salida>/g<g>/{kmc.json, control.csv, resultados_control.csv}  (después: kmc_dip prepare / slurm / fuse)
"""
import glob
import os
import shutil
import sys

from autoexp import kmc_planner as P
from autoexp import kmc_results as R

K_COTA = 198
K_DUDOSO = 197  # cortó en el bin k -> el último impreso es k o k-1: 196 = cortó en 196-197 (medido)


def ultimo_bin(d):
    """Índice k del último bin impreso en datos-*.dat (None si no hay dos filas consecutivas para sacar el paso)."""
    f = sorted(glob.glob(os.path.join(d, "datos-*.dat")))
    t = set()
    for line in open(f[0]) if f else []:
        try:
            soc, _, ti = (float(x) for x in line.split()[:3])
        except ValueError:
            continue
        if 0 < soc <= 1 and ti > 0 and all(map(lambda x: x == x and abs(x) != float("inf"), (soc, ti))):
            t.add(ti)
    t = sorted(t)
    pasos = sorted(b - a for a, b in zip(t, t[1:]) if b > a)
    if not pasos:
        return None
    paso = pasos[0]  # el menor salto = bins consecutivos (la copia liviana puede saltear filas)
    return t[-1] / paso - 0.5


def clase(d, r):
    """'medido' | 'dudoso' | 'cota' para una corrida terminada (rc=0)."""
    if r["filas"] == 0:
        return "medido"  # cortó en el primer intervalo: SoC 0
    k = ultimo_bin(d)
    if k is None:
        return "medido"
    return "cota" if k >= K_COTA - 1e-6 else "dudoso" if k >= K_DUDOSO - 1e-6 else "medido"


def reales(liv):
    """(g, row, col) -> (SoC, es_cota) de los pseudo terminados con checkpoint (1 réplica)."""
    out = {}
    for d in sorted(glob.glob(os.path.join(liv, "ef_pseudo_ckpt_*", "runs", "*"))):
        r = R.read_run(d)
        if r["status"] != "terminado" or not (0 <= r["value"] <= 1):
            continue
        c = clase(d, r)
        CLASES[c] = CLASES.get(c, 0) + 1
        out[(float(r["g"]), r["row"], r["col"])] = (float(r["value"]), c != "medido")
    return out


CLASES = {}


def aplicar(st, g, real):
    """Devuelve (medidos nuevos, cotas actualizadas) y modifica st en el lugar."""
    nm = nc = 0
    ps = P.st_pseudo(st)
    quedan = []
    for p in st["pseudo"]:
        i, j = int(p[0]), int(p[1])
        if (g, i, j) in real:
            v, cota = real[(g, i, j)]
            if cota:
                st["known_d"][(i, j)] = max(st["known_d"][(i, j)], v)
                quedan.append(p)
                nc += 1
            else:
                st["known_d"][(i, j)] = v
                nm += 1
        else:
            quedan.append(p)
    st["pseudo"] = quedan
    assert len(ps) == len(quedan) + nm
    return nm, nc


if __name__ == "__main__":
    kmc, liv, out, gs = sys.argv[1], sys.argv[2], sys.argv[3], [int(x) for x in sys.argv[4:]]
    real = reales(liv)
    print("pseudo terminados:", len(real), CLASES)
    for g in gs:
        src, dst = os.path.join(kmc, "g%d" % g), os.path.join(out, "g%d" % g)
        if os.path.exists(os.path.join(dst, "dip")):
            shutil.rmtree(os.path.join(dst, "dip"))
        os.makedirs(dst, exist_ok=True)
        st = P.load(os.path.join(src, "kmc.json"))
        nm, nc = aplicar(st, g, real)
        st["nota_reales"] = ("9/11: %d pseudo -> medidos (corrida terminada con checkpoint, último bin < %d); %d llegaron "
                             "(o casi) al nominal sin tocar el corte -> siguen como cota con max(pseudo, SoC alcanzado)"
                             % (nm, K_DUDOSO, nc))
        P.save(st, os.path.join(dst, "kmc.json"))
        for f in ("control.csv", "resultados_control.csv", "control_tipos.json"):
            if os.path.exists(os.path.join(src, f)):
                shutil.copy(os.path.join(src, f), dst)
        print("g=%+d: %d -> medidos, %d cotas subidas, quedan %d pseudo" % (g, nm, nc, len(st["pseudo"])))
