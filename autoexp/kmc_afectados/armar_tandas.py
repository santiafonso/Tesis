"""Tandas para re-simular con KMC-Galvanostatic-afectados.cpp (Maxi, 14/12/2026: 2da capa de tasas).

Mismos puntos que las reconstrucciones actuales (autoexp/kmc_ef_reales_1511/g<g>/kmc.json, 'known')
en log l >= -3, mas los puntos de control (control.csv) de cada g. Replicas: 2, salvo log l < -2.5 (1).
Reparte en NPARTES tandas balanceadas por costo estimado (duraciones de la campana vieja x 1.25, o
modelo t = c * SoC / l). Orden dentro de cada tanda: primero log l >= -2 (las rapidas, de la mas corta a
la mas larga: salen en horas), despues log l < -2 de la mas larga a la mas corta.

  python autoexp/kmc_afectados/armar_tandas.py   (desde la raiz)  ->  autoexp/kmc_afectados/parte_{1..4}.csv
"""
import csv, glob, json, re, collections, statistics as st
import numpy as np

G = [-8, -7, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4]
BASE = 'autoexp/kmc_ef_reales_1511'
LIV = 'autoexp/kmc_ef_estado/liviana_loops_0811'
OUT = 'autoexp/kmc_afectados'
NPARTES = 4
LMIN = -3.02          # log l minimo (acordado con Maxi 2/11: cortar en -3)
LENTO = 1.25          # nuevo / viejo, medido local (log l -2 y -1.5)
lx = np.linspace(2.0, -4.0, 128); le = np.linspace(-4.0, 2.0, 128)

dur = collections.defaultdict(list)
for f in glob.glob(LIV + '/*/runs/*/estado.txt'):
    m = dict(re.findall(r'(\w+)=(\S+)', open(f).read()))
    if m.get('rc') == '0' and 'segundos' in m:
        dur[(int(float(m['g'])), round(float(m['xi']), 3), round(float(m['el']), 3))].append(int(m['segundos']))

def estimar(g, i, j, soc):
    t = dur.get((g, round(lx[i], 3), round(le[j], 3)))
    if t: return st.median(t) * LENTO
    c = 230 if le[j] < -2 else 300
    return c * max(soc, 0.02) * 10 ** (-le[j]) * LENTO

pts = {}
for g in G:
    d = json.load(open(f'{BASE}/g{g}/kmc.json'))
    for k, soc in d['known'].items():
        i, j = map(int, k.split(','))
        if le[j] >= LMIN: pts[(g, i, j)] = dict(soc=soc, origen='base')
    for r in csv.DictReader(open(f'{BASE}/g{g}/control.csv')):
        i, j = int(r['row']), int(r['col'])
        assert abs(lx[i] - float(r['logxi'])) < 1e-5 and abs(le[j] - float(r['logell'])) < 1e-5
        if (g, i, j) not in pts and le[j] >= LMIN:
            pts[(g, i, j)] = dict(soc=float(r.get('kmc', r.get('soc', 0.5)) or 0.5), origen='control')

filas = []
for (g, i, j), p in pts.items():
    nrep = 1 if le[j] < -2.5 else 2
    filas.append(dict(row=i, col=j, logxi=f'{lx[i]:.6f}', logell=f'{le[j]:.6f}', xi=f'{10**lx[i]:.6g}',
                      ell=f'{10**le[j]:.6g}', g=g, nrep=nrep, est_h=round(estimar(g, i, j, p['soc']) / 3600, 3),
                      origen=p['origen']))

# reparto: LPT por costo total (est x nrep)
filas.sort(key=lambda f: -f['est_h'] * f['nrep'])
carga = [0.0] * NPARTES; partes = [[] for _ in range(NPARTES)]
for f in filas:
    k = int(np.argmin(carga)); partes[k].append(f); carga[k] += f['est_h'] * f['nrep']
campos = ['row', 'col', 'logxi', 'logell', 'xi', 'ell', 'g', 'nrep', 'est_h', 'origen']
for k, pa in enumerate(partes, 1):
    rapidas = sorted([f for f in pa if float(f['logell']) >= -2], key=lambda f: f['est_h'])
    lentas = sorted([f for f in pa if float(f['logell']) < -2], key=lambda f: -f['est_h'])
    with open(f'{OUT}/parte_{k}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, campos); w.writeheader(); w.writerows(rapidas + lentas)
    print(f'parte {k}: {len(pa)} puntos, {sum(f["nrep"] for f in pa)} corridas, {carga[k-1]:.0f} nucleo-h estimadas')
print('total', len(filas), 'puntos,', sum(f['nrep'] for f in filas), 'corridas,', round(sum(carga)), 'nucleo-h;',
      'base', sum(f['origen'] == 'base' for f in filas), 'control', sum(f['origen'] == 'control' for f in filas))
