"""Después de `kmc_dip fuse` en autoexp/kmc_ef_reales/g<g>/: control con los mismos puntos que el final original y una
copia combinada (finales originales + los g rehechos) para `finales_diapo.py`.

Uso: python -m autoexp.kmc_ef_estado.cerrar_reales <copia original de kmc_ef> <kmc_ef_reales> <salida combinada>
"""
import json
import os
import shutil
import sys

import numpy as np

from autoexp.kmc_ef_estado.pseudo_chequeo import leer, rms_control

orig, rea, out = sys.argv[1:4]
if os.path.exists(out):
    shutil.rmtree(out)
shutil.copytree(orig, out)
for d in sorted(os.listdir(rea)):
    fp = os.path.join(rea, d, "dip", "final.npy")
    if not os.path.exists(fp):
        continue
    gd = os.path.join(out, d)
    vals = {(int(r["row"]), int(r["col"])): float(r["value"]) for r in leer(os.path.join(gd, "resultados_control.csv"))
            if r["status"] == "terminado"}
    ctl = [(i, j, vals[(i, j)]) for i, j in ((int(r["row"]), int(r["col"])) for r in leer(os.path.join(gd, "control.csv")))
           if (i, j) in vals]
    viejo = json.load(open(os.path.join(gd, "control.json")))["fusion"]
    fin = np.load(fp)
    rms, mx = rms_control(fin, ctl)
    shutil.copy(fp, os.path.join(gd, "dip", "final.npy"))
    shutil.copy(os.path.join(rea, d, "kmc.json"), os.path.join(gd, "kmc.json"))
    c = {"fusion": {"rms": rms, "max": mx, "n": len(ctl), "psnr_equiv": float(20 * np.log10(1 / rms))},
         "fusion_con_pseudo": viejo}
    json.dump(c, open(os.path.join(gd, "control.json"), "w"), indent=1)
    json.dump(c, open(os.path.join(rea, d, "control.json"), "w"), indent=1)
    print("%s: control RMS %.4f -> %.4f (máx %.3f, %d pts)" % (d, viejo["rms"], rms, mx, len(ctl)))
