# autoexp/ — loop de experimentación automática (branch `autoexp`)

Objetivo (23/9): reconstruir el diagrama de fases 128×128 con **≤ 64 puntos consultados** y
**> 38 dB** de PSNR. Si no se llega, lo más alto posible. Métrica de avance: `mean_psnr` en los
`g` de desarrollo (-4.0, -2.0, -0.5), siempre reportada junto a `min_psnr` (el peor `g`).
Validación final de lo que gane: los 9 `g` negativos (`--gs all`).

## Archivos FIJOS (el loop no los modifica nunca)

- `oracle.py`: única vía para ver valores de la imagen. Cuenta y registra las consultas.
- `eval.py`: calcula el puntaje, verifica el presupuesto y que el registro sea real, y escribe
  `score.json`, `panel.png` y `leaderboard.csv`.
- `results/phase_diagram_g/*/sim_128.png`: la verdad.

## Archivos modificables

`sampling.py`, `interp.py`, `trial.py`, `optuna_worker.py`, `slurm/autoexp_*.slurm`, y las
perillas de `dip/restoration.py` (con los defaults históricos intactos).

## Reglas

1. **Ningún método mira la imagen real.** Solo `oracle.query()` y `oracle.observed()`. Los
   pseudo-puntos (valores inventados a partir de lo consultado) están permitidos y no gastan
   presupuesto. Una máscara tipo `frontier_mix`, que usa el campo denso, solo vale como cota de
   referencia y se anota como "oráculo" en la bitácora; nunca cuenta como resultado.
2. Un cambio por intento. Se corre `python -m autoexp.trial <nombre> '<params>'`, o el eval si
   la reconstrucción se hizo por otra vía, y se anota en `experimentos.md`: qué se probó, el
   puntaje y si queda o se descarta.
3. Si un cambio de código empeora el puntaje, se revierte con git. Los parámetros van en el
   nombre o la nota de la corrida, no en el código.
4. DIP corre en Mendieta (A30: ~12 min cada 16k iteraciones), nunca local (0.7 s/it en CPU).
   Interpolación y muestreo sí corren local, en segundos.
5. Todo lo que salga bien tiene que dejar una figura lista para diapositiva (`panel.png`).

## Cómo correr

```
# local, sin DIP (segundos)
./venv/bin/python -m autoexp.trial adapt48_tps '{"sampler":"adaptive","sampler_kw":{"n1":48},"recon":"rbf_tps"}' --note "..."
# cluster: estudio Optuna (4 workers en un mismo estudio)
sbatch slurm/autoexp_optuna.slurm          # desde ~/Tesis-autoexp en Mendieta
```

Clon de trabajo: local `~/Tesis-autoexp` (worktree del branch `autoexp`), y en Mendieta
`~/Tesis-autoexp` (worktree de `~/Tesis-frontier`, que tiene cambios locales propios: no
tocarlo). En los dos, `venv` y `results/phase_diagram_g` son symlinks al clon principal. En el
cluster, el worker usa `~/venv-autoexp` (py3.11 + optuna) y DIP usa `./venv` (py3.6).

## Usarlo con KMC real: `autoexp/kmc_planner.py`

```
python -m autoexp.kmc_planner init  --state kmc.json --budget 64 --sigma 0.01   # sigma: ruido de KMC (NRUNS)
python -m autoexp.kmc_planner next  --state kmc.json            # -> tanda_01.csv (row, col, logxi, logell, xi, ell)
#   ... correr KMC en esos puntos, armar resultados.csv con row,col,value (o logxi,logell,value) ...
python -m autoexp.kmc_planner add   --state kmc.json resultados.csv
python -m autoexp.kmc_planner next  --state kmc.json            # tanda siguiente, hasta "presupuesto completo"
python -m autoexp.kmc_planner reconstruct --state kmc.json --out mapa_kmc
python -m autoexp.kmc_planner simulate --g -2.0 --sigma 0.01    # prueba contra un mapa del continuo
```
Con 64 puntos son 9 tandas: 30 (grilla), 4-5 rondas de ~5 (bisección) y 3-4 de 4 (relleno).

En Serafín (`~/kmc/`: `kmc_fast` con gcc/12.3.0, `CS-40x20x40.xyz`, `kmc_tanda.slurm`), cada
tanda en su carpeta `~/kmc/tandas/g-4_tXX/` con `tanda.csv` y `logs/`:
```
sbatch ~/kmc/kmc_tanda.slurm tanda.csv     # 1 núcleo por corrida, NREP = 64 / puntos réplicas
python -m autoexp.kmc_results <carpeta traída> --out resultados.csv   # estado por rc (0/124/otro)
python -m autoexp.kmc_planner add --state autoexp/kmc/g-4/kmc.json resultados.csv
```
Estado del planificador para g=-4: `autoexp/kmc/g-4/` (kmc.json + tandas). El KMC siembra con
`srand(time(0))`: el slurm lanza de a una corrida por segundo para que las réplicas difieran.
Tiempo de corrida ~ 1/ℓ (piloto: 4 min en log ℓ=-0.5): log ℓ=-3.5 no entra en 48 h.

## KMC real: estado y cómo retomar (30/9)

- **g=-4 terminado**: 64 pts (56 medidos + 8 pseudo), mapa final `autoexp/kmc/g-4/dip/final.png`,
  control con 10 puntos no usados `control.{json,png}`: fusión TPS+DIP RMS 0.027 (máx 0.068) vs TPS
  0.043; el continuo usado como sustituto da 0.14. **Pendiente**: el job largo de Serafín
  (`kmc.json["largos"]`, puntos (102,10),(105,10) de log ℓ=-3.53) → al terminar, `kmc_results` +
  `kmc_planner add` (reemplazan los pseudo: hay que sacarlos de `pseudo` o forzar el valor) y rehacer
  `kmc_dip prepare` / DIP en Mendieta / `fuse` y `kmc_control eval`.
- **g=-3..4 en curso**: un loop por g (`autoexp/kmc/g<g>/`, `auto.log`), σ=0.005 (ruido medido entre
  réplicas 0.002–0.006). `scripts/kmc_auto_all.sh` relanza los pendientes (crontab @reboot). Opciones por
  g en `kmc.json["auto_args"]` (tag, race=false; g -3,-1,1,3 mandan los lentos a Serafín).
- **Desde 3/10: nodos reservados en Serafín.** Mulatona quedó inusable (4 nodos caídos) y la cola de
  Serafín es de ~1 día por job. Se pidieron 4 jobs `slurm/kmc/contenedor.slurm` (nodo entero, 48 h,
  `sleep`): 430560 = g0,g2 · 430561 = g4,g-2 · 430562 = g-1,g1 · 430563 = g-3,g3
  (`auto_args.reuse_job`, `reuse_cores` 32). Cada loop corre sus tandas como step adentro; las partes
  que esperaban en cola quedaron canceladas con `"hold": true` y `migrate()` las pasa al nodo cuando
  arranca. Si el nodo está en cola, el loop espera; si se termina (< 8.5 h), vuelve a mandar jobs
  normales a Serafín. **Al vencer (48 h) hay que pedir contenedores nuevos** (lo manda el usuario) y
  actualizar `reuse_job`.
- **Desde 4/10 los loops corren en el login de Mendieta**, no en la PC (`~/Tesis-autoexp`, con
  `PYBIN=~/venv-autoexp/bin/python scripts/kmc_auto_all.sh`; la clave de Mendieta está autorizada en
  Serafín, Mulatona y Mendieta). **El estado vivo (`autoexp/kmc/g*/kmc.json`, logs, tandas) está allá**:
  para traerlo, `rsync -a siaosorio@mendieta.ccad.unc.edu.ar:Tesis-autoexp/autoexp/kmc/ autoexp/kmc/`.
  Nunca correr loops en los dos lados a la vez (mandarían tandas dobles): el `@reboot` del crontab
  local tiene que estar comentado mientras corran en Mendieta.
- **4/10: pseudo = cota, relleno lejos de log l bajo.** (1) Los pseudo (KMC cortado por tiempo) son
  cotas inferiores: la reconstruccion usa `kmc_planner.recon_points` (valor = max(cota, TPS de lo medido),
  techo = maximo medido) + `lower` en `interp.cliff`. Antes entraban como valores y en g=+3 armaban un
  escalon falso a log Xi = -1.6 (cota 0.16 donde la rampa vale ~0.5). (2) `MIN_LOGELL_FILL = -3.3`: el
  relleno no elige log l < -3.3 (en g=-4 ni 48 h alcanzan en log l = -3.53; el relleno viejo mandaba casi
  todo a log l = -4). Se cancelaron las 7 tandas en vuelo que estaban ahi. g3 y g-4 se rehacen
  (`dip_v1/`, `control_v1.*` = lo viejo). Control extra en la zona izquierda de g3:
  `autoexp/kmc_control_zona.py` -> `autoexp/kmc/g3/control_zona.*`. (3) **La biseccion estaba apagada en
  g = -3, -2, 0, +1, +4**: el chequeo de forma la apagaba si la grilla violaba la monotonia, y en KMC la
  franja log Xi >= 1.4 da un poco menos que la de abajo (0.74 vs 0.98). Ahora solo la apaga un cero
  arriba/izquierda de un valor alto (`interp.zero_violations`), y no biseca columnas con log l < -3.3.
  (4) g1 y g4: presupuesto 96 (sin acantilado claro; en el continuo, 64 -> 96 suma 3-5 dB).
  (5) Una sola reconstruccion para todos los g: si `interp.cliff` no encuentra borde, ahora hace TPS +
  cotas + monotonia + techo (antes devolvia la TPS sola). g3 y g-4 no cambian; continuo g=+2/+4: +0.35 dB.
- **4/10 noche: presupuesto 96 en los 9 g** (en el continuo, 96 = 9/9 g >= 40 dB sin DIP, `runs/VAL9_96pts`;
  g3 con 64 no quedo bien). g-4 y g3 vuelven a correr (+32): lo de 64 quedo como `dip_64/`, `control_64.*`,
  `mapa_kmc_64.*`; `control.csv` se conserva (mismos puntos de control, sin KMC nuevo). Backup de los
  kmc.json previos: `autoexp/kmc/_backup_64_1004_1919/` (en Mendieta). Ojo: `pkill -f "autoexp.kmc_auto
  --state"` dentro de un `ssh '...'` mata la propia sesion (el patron esta en su linea de comando).
- **5/10: NODE_FAIL de los 4 contenedores** (4/10 20:50; Slurm los reencoló y volvieron 5/10 01:07,
  así que vencen 7/10 ~01:07). Los steps de la instancia vieja desaparecen de `sacct`: antes eso daba "?"
  (= red caída) y los loops esperaban para siempre (~16 h perdidas). Ahora `job_state` da `LOST` y
  `migrate()` relanza la tanda como step nuevo. g=-4 ya no usa Mulatona (`auto_args`: todo a Serafín,
  como step en 430561).
- **Mapa KMC denso 64×64 de g=-4** (pedido del profe, 5/10): `autoexp/kmc_grid.py`. 3392 puntos (log ℓ ≥ -3,
  las 11 columnas de abajo no entran en 48 h y quedan en gris), 1 réplica, 4 partes round-robin, ~3700
  núcleo-h estimadas. Serafín deja **4 jobs corriendo por usuario** (`AssocMaxJobsLimit`) y los 4 son los
  contenedores, así que la grilla corre **adentro de ellos con `nice -n 19`** (usa los núcleos que los loops
  dejan libres): parte k = `~/kmc/tandas/g-4_grid64_p{k}/` en 430560/61/62/63, lanzada con
  `srun --jobid=<cont> --overlap -N1 -n1 -c64 nice -n 19 bash ~/kmc/kmc_tanda.slurm tanda.csv` (reenviar
  retoma). Al final: `kmc_results` por parte + `kmc_grid mapa` → `autoexp/kmc/g-4/grid64/mapa.png`
  (crudo | continuo | diferencia). Sirve también de control denso para la reconstrucción de 96 puntos.
- **g = -8 … 4 de a 1** (pedido de los profes, 5/10): se sumaron g = -5, -6, -7, -8 con el mismo
  procedimiento (96 pts, σ 0.005), como steps de 16 núcleos: g-5 → 430560, g-6 → 430561, g-7 → 430562,
  g-8 → 430563 (y g-4 → 430561, 16 núcleos). Continuo de referencia: `GS_LIST="-5.0 -6.0 -7.0 -8.0"
  sbatch --array=0-3 slurm/phase_diagram_g.slurm` en Mendieta (job 1179537).
- **Control nuevo** (5/10): `kmc_control pick` elige 32 puntos, 3/4 sorteados con peso puntaje² donde
  puntaje = |rec − continuo| + |∇rec| (lo que más se aparta del continuo + el frente) y 1/4 uniformes;
  log ℓ ≥ -2.7. Deja `control_critico.png`. El control viejo de 10 puntos de g-4 y g3 quedó como
  `control_10.csv`, `resultados_control_10.csv` y `kmc.json["control_parts_10"]`.
- **Relevo de contenedores (5/10)**: pedidos 430773/74/75/76 (en cola por `AssocMaxJobsLimit`, arrancan
  cuando vencen 430560/61/62/63 el 7/10 ~01:07). Cada g tiene `auto_args.reuse_next`: `holder()` pasa solo
  al nuevo cuando corre, y mientras está en cola espera ("wait") en vez de mandar jobs sueltos. La grilla
  la releva `scripts/grid64_relevo.sh` (corriendo en el login de Mendieta, log en
  `autoexp/kmc/g-4/grid64/relevo.log`). Para el próximo relevo: pedir 4 más
  (`cd ~/kmc/contenedor && sbatch ~/kmc/contenedor.slurm` en Serafín), poner `reuse_next` y relanzar los loops.
- **Control: críticos vs al azar**: `kmc_control pick` escribe `control_tipos.json` y `eval` reporta
  `fusion_critico` / `fusion_uniforme` aparte en `control.json` (y los pinta distinto en `control.png`).
- **Procedimiento vs puntos al azar en el continuo**: `python -m autoexp.kmc_vs_random` → 
  `autoexp/kmc/comparacion_random/{psnr.csv,psnr.png,mapas.png}` (96 pts, σ 0.005, 10 semillas; el azar con
  nuestra reconstrucción y con TPS sola). g -8…-5 agregados 5/10 (merge a mano en psnr.csv).
  Resultado 5/10: el procedimiento gana +31-32 dB en g -8…-5, +28 en g=-4, +14-23 en g -3…-1 y g=1, +3-5 en g=0 y g ≥ 2;
  TPS sola sobre el azar da lo mismo que nuestra reconstrucción (±0.4 dB). Diapo en `presentacion4_autoexp`
  (`fig_vs_random`, lee `psnr.csv` + `ejemplos.npz`).
- **Clusters**: Mulatona desaloja (partición `batch` de la cuenta `iate` pisa `mono`/`short`); Serafín no
  (nodo entero, cola larga). Corridas de log ℓ ≤ -3 tardan 1.5–3 días: solo en Serafín, o pseudo.
  Un job propio corriendo se puede reusar con `srun --jobid=<id> --overlap` (`--reuse-job`).
- **7/10: los puntos medidos mandan** (`interp.cliff(honor=tol)`, `kmc_planner.recon_kw` lo pone en
  max(2σ, 0.01)). El KMC no es monótono en Ξ (franja de log Ξ alto más baja) y las cotas + proyección monótona
  usaban esos puntos como techo de toda la columna: en g=-8 la TPS erraba 28/75 puntos medidos por > 0.1
  (0.98 → 0.67) y el control daba RMS 0.30. Ahora los pares contradictorios no ponen cotas y al final se suma
  la TPS de los residuos (`interp.honor_points`, también sobre el final de `kmc_dip fuse`). Control TPS:
  g=-8 0.296 → 0.017, g=-4 (10 pts) 0.033 → 0.008, g=3 0.006 → 0.012. g=-8 rehecho (lo viejo: `dip_v1/`,
  `control_v1.*`, `mapa_kmc_v1.npy`). Solo afecta al KMC (sin `honor` el continuo queda igual).
  OJO: el loop termina cuando el planificador (re-jugado con las reglas actuales) no pide más, no al llegar a
  96 conocidos: los g con puntos de antes del 4/10 piden algunos más (g=-2: ~19). El usuario dijo que está bien.
- **7/10: relleno sin la franja de log Ξ alto.** En g=-8 la grilla (30) y la bisección (hasta 49) andaban bien,
  pero el relleno LOO mandó 30 de sus 47 puntos a log Ξ ≥ 1.3: ahí el KMC da corridas "sospechosas" (terminan
  rc=0 en 4-10 min con SoC ≈ 0 y E final 0.25-0.37, contra ~1-2 h, 0.99 y E 0.05-0.10 de las normales) y
  réplicas bimodales (0.99/0.99/0.99/0.00), así que el error LOO ahí nunca baja. Ahora: `MAX_LOGXI_FILL = 1.4`
  (`min_row` en `sampling.loo_fill`: ni se elige ni aporta error LOO), los pseudo no aportan error LOO (`skip`),
  y `kmc_results` usa la mediana de las réplicas + columna `bimodal`. Los 12 loops se relanzaron (9:36); g=-8
  queda fuera (DIP en curso). **Pendiente: preguntar a los profes por qué pasa** (lista en
  `autoexp/kmc/pseudo_por_g.csv`, figura `autoexp/kmc/g-8/pseudo.png`).
- **8/10: bimodales viejos recargados con la mediana.** 12 puntos cargados antes del 7/10 tenian el promedio
  de replicas bimodales (p. ej. 0.98/0.99/0.99/0 -> 0.74): g -8 (3), -7, -5 (3), -3 (2), -2 (2), 4. Arreglados
  en los kmc.json de Mendieta con `autoexp/kmc/fix_bimodal.py` (alla, sin commitear). g=-7 y g=-8 rehacen
  el final (lo viejo: `dip_pre_mediana/`, `mapa_kmc_pre_mediana.*`, `control_pre_mediana.*`).
- **8/10: mapa 64x64 de g=-4 armado**: `autoexp/kmc/g-4/grid64/mapa.png` (copia liviana en `crudo/`, en
  Serafin `~/kmc/grid64_liviano/`). 3392 puntos, RMS vs continuo 0.234. La franja log Xi >~ 1.3 con
  log l < -1.5 da SoC ~ 0 entera (no puntos sueltos), el acantilado esta corrido a Xi bajo y hay
  pixeles sueltos en ~0 dentro de la zona de SoC alto. Pendiente revisarlo con el usuario.
  Figura "cruda" para los profes (solo terminadas, sin continuo): `grid64/mapa_crudo.png`.
  **Resto de la grilla** (pedido del usuario, tope 24 h por corrida): columnas log l < -3 + los 40
  cortados (a las 36 h por fin de contenedor, no por lentos), 744 puntos en `grid64/resto/parte_{1..4}.csv`
  -> Serafin `~/kmc/tandas/g-4_grid64_resto_p{k}/`. `scripts/grid64_resto.sh` (login de Mendieta) las
  lanza en los contenedores 431233-36 cuando arrancan (9/10 ~01:07). Tiempo por corrida (nucleo propio)
  ~ 8x por unidad de log l: -3.05 ~22 h, -3.5 ~59 h, -4 ~157 h; con nice 19 ~2x. Lo de log l < ~-3.1
  sale como cota a las 24 h. Para terminarlas haria falta checkpoint en el KMC (Serafin/Mulatona/Mendieta
  cortan a 48 h; la `batch` de 7 d de Mulatona es solo cuenta `iate`).
- **10/10: KMC con checkpoint, corridas sin tope** (para ver si el techo bajo de g=+4, SoC max medido 0.86 vs
  ~1 del continuo, es real o efecto de las cotas en log l < -2.5). `KMC_CKPT=1` en el entorno -> guarda el
  estado completo (red, generador, tasas y Fenwick) en `ckpt-*.bin` cada `KMC_CKPT_EVERY` s (600) y al
  SIGTERM; relanzar en la misma carpeta retoma **bit a bit** igual (probado: md5 identico cortando 2 veces y
  contra el binario viejo). Sin la variable el binario es el de siempre. En Serafin `~/kmc/kmc_ckpt`
  (fuente en `~/kmc/ckpt_src/`), step `slurm/kmc/kmc_largo.sh` (no borra datos si hay checkpoint) y
  `scripts/kmc_largo_relevo.sh` (login de Mendieta) lo pasa de contenedor en contenedor. Tanda: 6 puntos
  g=4 x 2 replicas (`autoexp/kmc/g4/largos_ckpt/tanda.csv`, Serafin `~/kmc/tandas/g4_largos_ckpt/`):
  5 de las cotas (log l -3.53 a -2.54) + el punto medido mas alto (0.859, log l -2.02) como referencia.
  Lanzado 10/10 18:00 en 431234 -> 431940 (log `autoexp/kmc/g4/largos_ckpt/relevo.log` en Mendieta).
  log l -3.53 tarda ~2.5 d: para los contenedores siguientes relanzar el relevo con los IDs nuevos.
- Estado de todo: `for d in autoexp/kmc/g*/; do tail -2 $d/auto.log; done`; figuras por g:
  `estado.png`, `avance.png`, y al final `dip/final.png`, `control.png`.
- Anomalía del KMC para consultar: log Ξ ≥ 1.4 y log ℓ ≤ -3.5 → SoC ≈ 0 en ~3 min (continuo ~1),
  reproducible (6/6 semillas).
- **Presentación siguiente (`presentaciones/presentacion6_05_10/`)**: los g negativos se muestran SIEMPRE con
  KMC (el continuo solo como referencia, o donde se mide el método contra imagen completa). Para actualizarla:
  copiar `autoexp/kmc/g*/kmc.json` desde Mendieta; para la grilla, en Serafín armar una copia liviana
  (`estado.txt` + `tail -5` de cada `datos-*.dat`, ~0.5 MB; las carpetas pesan 750 MB por parte), bajarla con
  `rsync -e "ssh -J siaosorio@mendieta.ccad.unc.edu.ar" siaosorio@serafin.ccad.unc.edu.ar:...`, `kmc_results`
  por parte, y `figuras.py --grid <carpeta>` + `make_presentacion6_05_10.py`. `kmc_grid mapa` ya no mete las
  cotas (corridas en curso) en la diferencia ni en el RMS.
- **12/10: transectas sobre la tendencia KMC − continuo** (pedido del usuario: "tirá puntos donde va la
  tendencia de la diff para ver si sigue en la misma dirección"). Tendencia medida en los mapas finales: el
  acantilado del KMC está corrido en log Ξ ≈ 0.087·g + 0.05 (−0.85 en g=−8, +0.6 en g=+4) y, para g<0, la
  caída en ℓ se adelanta (−1.2 en g=−8, ~0 en g≥−2). 230 puntos (1 réplica): cruzan el acantilado en
  log ℓ = −2, −1, 0 y, para g≤−2, la caída en log Ξ = 1, 0, desde el continuo hasta lo extrapolado ±0.25.
  `autoexp/kmc/tendencia/` (tanda.csv, p1-4.csv, tendencia_pts.py; todos_finales.py = figura de los 13 g
  con continuo, diferencia y puntos de control). Corren como steps en los contenedores 431939/41/42/40
  (Serafín `~/kmc/tandas/tendencia_p{1..4}/`), tope 10 h; los contenedores terminan 13/10 ~01:15.
  NO se cargan en los kmc.json de los loops: analizarlos aparte (`kmc_results` por parte).
  Verificado: todas las tandas corrieron con su propio g (estado.txt), misma fuente en Serafín y Mulatona.
  scp a Serafín se cuelga: copiar con `ssh host "cat > archivo" < archivo`.
- **12/10: bug en `kmc_results` (filas basura al final de `datos-*.dat`).** Algunas corridas siguen escribiendo
  después del final: 2-6 filas con SoC 0 y E 0 o -inf (y t creciente). Se descartan las -inf, pero la fila con
  E = 0.000 se toma como última → SoC 0. Ejemplos de la grilla 64×64: r006 c025 da 0 y en realidad es 0.90; r022 c022
  da 0 y es 0.97; r014 c027 da 0 y es 0.93 (son los 7 píxeles sueltos en 0 dentro de la zona amarilla). En los loops: g-1 (13,23)
  quedó en 0.0 por esto (1 sola réplica "terminada"). Afectadas: g -8 (2 pts), -5 (4), -3 (3), -2 (1), -1 (2);
  casi todas tapadas por la mediana. Arreglo pendiente: tomar el SoC máx de las filas válidas.
  **g-1: loop detenido y DIP 1180008 cancelado (12/10)** hasta corregir esos puntos. Además (14,21), (16,18),
  (13,26) de g-1, (15,20) de g-5 y (16,18), (19,15) de g3 tienen una réplica "terminada" por debajo de la cota de
  las cortadas (0.25 contra 0.33-0.5): son bimodales en la zona anómala → usar la cota.
  Grilla 64×64 completa: `grid64/final_1012/mapa.png` (4096 puntos, 499 cotas a 24 h en log ℓ < -2.9).
- **12/10 tarde: lector corregido y aplicado.** `kmc_results`: (1) saca las filas basura del final (SoC 0 con E 0);
  (2) si las réplicas cortadas ya superan la mediana de las terminadas por > 0.05 → el punto queda como cota.
  Re-leídas todas las tandas (`~/.cache/kmc_auto` en Mendieta, `~/reeval/`): 33 cambios reales en g -8,-7,-6,-5,
  -3,-2,-1,+3 (casi todos +0.01-0.07; grandes: g-1 4 pts, g-5 (15,20), g3 (19,15),(16,18) → cotas; g-8 hasta +0.13).
  Backups `kmc_pre_1012.json`. g-1 (13,23) (1 réplica terminada en 0.25, 7 colapsadas) → cota a mano.
  Relanzados los loops de g -1, -5, -8, +3 (rehacen DIP final + eval del control con los mismos puntos de control;
  lo viejo en `dip_pre_1012/`, `control_pre_1012.*`; g-1 roto en `dip_roto_1012/`).
- **12/10: grilla 64×64 hasta el final, con checkpoint.** Las 499 cotas (log ℓ ≤ -2.86) se corren de cero con
  `kmc_ckpt` (1 réplica, `NREP=1`): Serafín `~/kmc/tandas/g-4_grid64_ckpt_p{1..4}/` (partes en
  `grid64/ckpt/parte_k.csv`, ~8300 núcleo-h cada una, la más larga ~6.6 d). Un relevo por parte en el login de
  Mendieta (`scripts/kmc_largo_relevo.sh`, ahora con `NREP`), logs `grid64/ckpt/relevo_p{k}.log`. Arrancaron
  en 431939/41/42/40 (vencen 13/10 ~01:15). **Cada 48 h: pedir 4 contenedores nuevos (el usuario) y relanzar
  los 4 relevos con los IDs nuevos** (`NREP=1 setsid nohup scripts/kmc_largo_relevo.sh <dir> 64 "<id>"`).
  Comparación reconstrucción de 96 pts vs crudo: `grid64/vs_reconstruccion.py <dir> final.npy kmc.json`.
- **12/10: relevo a 432112-15** (pedidos por el usuario). `kmc_relevo.sh 431939:432112 431940:432113 431941:432114
  431942:432115 431233:432112 430776:432113` + relevos de la grilla (`NREP=1`) y de `g4_largos_ckpt` con los IDs
  nuevos. Los jobs sueltos en cola (controles 431953/55 y 432108-10 de g-5/g-8) quedaron con `scontrol hold`
  para que los contenedores arranquen primero; los loops los migran como steps (migrate ve PENDING).
  Si algo no migra: `scontrol release <id>`.
- **Figura del crudo para los profes**: `grid64/figura_profes.py` → `grid64/final_1012/crudo_profes.png` (KMC
  64×64 con la zona cortada a 24 h rayada, borde del continuo, línea de tendencia + transectas; y KMC − continuo).
  Corrige 9 puntos del bug de filas basura (`correccion_filas_basura_1012.txt`, leído de los datos completos en
  Serafín). La zona de SoC ≈ 0 arriba a la izquierda es real (no es el bug).
- **13/10: mandado a los profes (WhatsApp) el crudo 64×64 `grid64/final_lector/crudo_solo.png`** (lector
  corregido; el de `final_1012/` nunca se mandó). Se les dijo: SoC=0 arriba del gráfico, patrón en todos los g
  (el punto log Ξ 1.43 / log ℓ -3.53 es "sospechoso" en los 13 g, `pseudo_por_g.csv`), y que la zona rayada
  se termina con checkpoint para tener el 100 % terminado. Preguntas abiertas: (1) zona log Ξ ≳ 1.3, ℓ bajo: termina en minutos sin intercalar (SoC ~0, E final ~0.28 V), continuo ~1,
  bimodal según semilla en el borde; (2) franja log Ξ 0.9–1.8: la adsorción no sigue la corriente impuesta
  (SoC 10–15 % atrasado, termina por fin del tiempo nominal sin tocar el corte) → salpicado verde con 1 réplica;
  (3) ¿está bien terminar por tiempo nominal y no por corte? Pendiente según respuesta: 4 réplicas en esa franja
  (11–18 h por corrida) o mirar tasas/paso de tiempo en el código.
- **13/10: causa del SoC ≈ 0 arriba del mapa → `autoexp/kmc/investigacion_soc0/NOTAS.md`.** Al cambiar `mui`
  solo se actualizan las tasas de ads/des del sitio tocado + vecinos (el resto de la superficie queda con `mui`
  viejo). Con refresco de toda la superficie, el punto log Ξ 2 / log ℓ -1.33 carga normal; un punto normal no
  cambia. Las tasas viejas están también en la versión vieja sin optimizar, pero ahí carga bien: la optimizada
  calcula las tasas iniciales con el `mui` resuelto (E ≈ +0.35 V) y la vieja con `mui = 0`, y los sitios que
  nunca se tocan quedan congelados en ese valor → el SoC ≈ 0 lo dispara el orden de inicialización de la
  optimizada (14/10, detalle en NOTAS.md). Corridas en Serafín `~/kmc/investigacion_soc0/`. Pendiente:
  decidir con los profes si se agrega `RefrescarSuperficie()` (2-20× más lento) y se rehace la zona. Los profes respondieron por audio (13/10): "debe ser un error",
  "fijate si son NaN" (no lo son), y que en extremos el dt puede no integrar bien saltos de potencial.
- **14/10: segundo bug del KMC, escritura fuera del arreglo (de acá salen TODOS los NaN).** El código no tiene fin por
  tiempo: si la corrida pasa el tiempo nominal (200 intervalos, `Nbins`) sin tocar el corte, l.337-348 escriben en
  `MUs/tita[Time_i >= 200]`, pisan otras variables y a los ~6 intervalos `mui` = NaN → el `while (mui < muoff)` sale con
  rc=0 (filas basura del final). 41 de 67 `datos` completos locales terminan así; ningún NaN dentro de los 200. No causa
  el SoC ≈ 0 (ya era 0 antes). El continuo (`galpynostatic/lib/map.cpp`, `while (pot_i > vcut)`) corre hasta el corte
  sin tope → propuesta: agrandar arreglos + tope `NbinsMax`. Ojo: la basura puede parecer válida (SoC 0.085, E -0.18).
  Tanda con `RefrescarSuperficie()` (40 pts, `~/kmc/tandas/g-4_refresco_{a,b}`) terminada: zona SoC 0 → 0.97; log Ξ ≤ 1.1
  cambia ≤ 0.04; log Ξ alto / log ℓ -0.5 baja 0.03-0.08; vs reconstrucción 96 pts RMS 0.029 (64 pts: 0.033). La caída
  adelantada en ℓ (log ℓ 0: 0.40 vs 0.66 continuo) sigue igual con el arreglo; el corrimiento del acantilado en Ξ no se midió.
  Resumen para la reunión del 15/10: `autoexp/kmc/investigacion_soc0/para_profes.txt`.
- **16/10: crudo 64×64 de g=-4 con el código corregido** (`RefrescarSuperficie()`, binario `~/kmc/refresco/kmc_ckpt`
  enlazado como `kmc_fast`; el fin por NaN NO está corregido, igual que el crudo viejo, para comparar solo el error 1).
  log ℓ ≥ -2.5 (48 columnas, 3072 pts, 1 réplica; ℓ más bajo tardaría semanas), estimado ~5600 núcleo-h, corrida más
  larga ~34 h. Tandas `autoexp/kmc/g-4/grid64_refresco/parte_{1..4}.csv` → Serafín `~/kmc/tandas/g-4_grid64_refresco_p{k}/`,
  jobs sueltos 433568-71 (`sbatch --time=2-00:00:00 --export=ALL,KMC_DIR=$HOME/kmc/refresco ~/kmc/kmc_tanda.slurm`).
  Al terminar: `kmc_results` por parte + `kmc_grid mapa` y comparar contra `grid64/final_lector/mapa_corregido.npy`.
  **Plan (usuario, 16/10):** ver primero el crudo corregido vs el viejo y recién en base a eso decidir cómo seguir con las
  reconstrucciones de los demás g (rehacer con el binario corregido o no). Los loops de g0 y g-4 seguían vivos en Mendieta
  (presupuesto completo 12/10, en la etapa final DIP/control, con el binario viejo).
- **16/10: prueba g=+4 con el binario corregido** (¿el techo 0.86 / el verde de g=+4 es el bug?). 12 puntos medidos de
  g4 × 5 réplicas (nodo entero obligatorio en Serafín: ≥ 60 CPUs): 6 en la meseta (log Ξ ≥ 0.2, KMC 0.78-0.86 vs continuo
  0.94-0.97) y 6 en el acantilado (log Ξ -1.9 a -0.6, KMC 0.2-0.3 por debajo del continuo). `autoexp/kmc/g4/refresco_prueba/tanda.csv`
  → Serafín `~/kmc/tandas/g4_refresco_prueba/`, job 433574 (con 4 jobs/usuario arranca cuando termine una parte del crudo).
  Comparar contra `kmc.json["known"]` de g4 en Mendieta. Diagnóstico previo: en g<0 el verde está en log Ξ ≥ 0.9 con KMC
  0.2-0.4 debajo del continuo (zona del bug); en g=+4 el verde está en todo el mapa y el SoC máx medido es 0.86.
- **16/10: Maxi confirmó el arreglo del error 1** (WhatsApp, 15:01): "idealmente la actualización siempre es local, a menos
  que necesite recalcular el potencial, que ahí lo hace para todos los sitios de la superficie" / "para el potencial
  necesitás todas las tasas". Es lo que hace `RefrescarSuperficie()` (solo dentro del `if (g_need_potencial)`). La reunión
  pasó al lunes 19/10: llevar el crudo 64×64 corregido vs el viejo. Captura del código: `investigacion_soc0/bug1_codigo.png`.
- **16/10: tercer error, confirmado por Maxi (15:10): `CalcularEf` en `Actualizar` (l.628).** La energía del sitio destino
  cuenta como vecino al propio ion que salta (el origen sigue `Ocup = 1`; `numvec` = `numven`) → J1 de más en todos los
  saltos → difusión × exp(−g/12) (g=−8 ×1.95, g=−4 ×1.40, g=+4 ×0.72). También en la versión vieja (l.888). Arreglo:
  `dE = (CalcularEf(i, jv) - J1) - Esitio`. El crudo corregido que corre (433568-71) y la prueba g4 (433574) NO lo tienen.
- **16/10 15:44: binario con los dos arreglos en uso.** Serafín `~/kmc/refresco/kmc_fast -> kmc_ckpt_ef` (fuente
  `KMC-Galvanostatic_noclus_param_claude_ef.cpp` = checkpoint + `RefrescarSuperficie()` + `- J1` en l.638; local
  `investigacion_soc0/kmc_ckpt_refresco_ef.cpp`). El de solo refresco quedó como `kmc_ckpt`. Los jobs en cola 433568-71
  (crudo) y 433574 (g4) arrancan con este. Probado local (`investigacion_soc0/run_ef_*`, -DFIXEDSEED): el punto anómalo
  carga como con solo refresco, el normal igual. Loops de g0 y g-4 en Mendieta detenidos (binario viejo).
- **18/10: adelanto local del crudo con los dos arreglos (24 pts g=-4)**: `kmc/investigacion_soc0/comparacion_ef/`
  (log Ξ 2…0 × log ℓ -1.05, -0.48, 0; binario `kmc_ef_rand`, 1 réplica). Figuras `comparacion_soc.png` (viejo / solo
  superficie / ambos / continuo) y `curvas_E_soc.png`. log ℓ -1.05 casi igual; con `- J1` el SoC baja en log ℓ -0.48
  (~0.80 → 0.67) y 0 (~0.41 → 0.31): la difusión queda más lenta (antes ×1.40 en g=-4) y el KMC se aleja más del
  continuo (0.88 / 0.66). En `curvas_E_soc.png` el "viejo" y "solo superficie" del punto normal son corridas locales
  cortadas (rc=143), no terminan.
- **19/10 (mañana): adelanto del crudo corregido** (433568-71 arrancaron 19/10 04:13-07:22, ~45 h): 153 terminados +
  256 en curso, todos en log ℓ -2.48…-1.90. `autoexp/kmc/g-4/grid64_refresco/adelanto_1910/adelanto.png` (+ `adelanto.py`,
  `res_p*.csv` de una copia liviana). La zona de SoC 0 arriba (log Ξ ≥ 1.8) pasa a 0.87-0.97; el acantilado en Ξ no se
  mueve; el resto cambia ≤ 0.09. RMS vs continuo en los 48 no triviales: 0.373 viejo → 0.238 corregido.
- **19/10 10:17: reconstrucción de los 13 g relanzada con el KMC corregido** (pedido del usuario, sin esperar el crudo).
  Estados nuevos en `autoexp/kmc_ef/g<g>/` (en Mendieta; los viejos de `autoexp/kmc/` quedan intactos): 96 pts, σ 0.005,
  mismo muestreo, tag `g<g>_ef`, todo a Serafín, `auto_args.kmc_dir = $HOME/kmc/refresco` (binario `kmc_ckpt_ef`: refresco de
  superficie + `- J1`; el fin por NaN después de 200 intervalos sigue sin corregir). `kmc_auto` ahora pasa `KMC_DIR` a
  `kmc_tanda.slurm` (opción `kmc_dir`/`--kmc-dir`) y `scripts/kmc_auto_all.sh` toma `KMC_ROOT` (lanzado con
  `KMC_ROOT=autoexp/kmc_ef PYBIN=~/venv-autoexp/bin/python`). Tanda 1 = 26 jobs sueltos (433731-54) en cola por
  `AssocMaxJobsLimit` detrás del crudo corregido (433568-71, ~45 h). Sin contenedores: cuando el usuario los pida, poner
  `reuse_job` (y `reuse_cores` 16) en los `auto_args` y relanzar los loops para que migren lo pendiente.
- Figura de los 13 g regenerada con el estado de Mendieta del 19/10: `autoexp/kmc/tendencia/todos_finales.png` (copia de los
  finales en `tendencia/kmc/`; la del 12/10 quedó como `todos_finales_1210.png`).
- **19/10 10:40: contenedores 433757-60** (pedidos por el usuario, en cola detrás del crudo). `reuse_job`/`reuse_cores 16`:
  433757 = g -8,-4,0,4 · 433758 = g -7,-3,1 · 433759 = g -6,-2,2 · 433760 = g -5,-1,3. Los 26 jobs sueltos de la tanda 1
  (433731-56) quedaron con `scontrol hold` para que arranquen primero los contenedores; los loops (relanzados) los migran
  como steps. 433574 (prueba g4) sigue en cola normal y va a tomar uno de los 4 lugares.
  19/10 tarde: cancelados los controles viejos en hold 431953/55 (g-4/g0 lentos, binario viejo).
- **19/10 tarde: queja del CCAD (Wolo) por carga al BeeGFS de los homes de Serafín.** Causa: `Vmd()` (venía en el KMC
  original) grababa una trayectoria `vmd-*.xyz` de ~150 MB por corrida en el home (256 a la vez) que después se borraba.
  Arreglo: el KMC graba el vmd solo con `KMC_VMD=1` (los 3 binarios de Serafín recompilados, `datos` idénticos al
  viejo con la misma semilla; backups `*.bak_1910`), y `kmc_tanda.slurm`/`kmc_largo.sh` corren cada corrida en
  `/scratch/$USER` del nodo (local, 1 TB; no se ve desde el login) y copian al home datos/parametros/kmc.out (+ckpt)
  cada `SYNC`=600 s y al final. Crudo corregido cancelado y relanzado como 434241-44 (mismas carpetas, saltea rc=0);
  433574 y los contenedores 433757-60 en hold hasta que arranque el crudo: los suelta un vigilador en el login de
  Serafín (`until` ninguno de 434241-44 en PD → `scontrol release`, log `~/kmc/release_1910.log`).
  19/10 17:20: los 26 sueltos de la tanda 1 (433731-56) **cancelados** y marcados `"hold": true` en los kmc.json
  (backup `autoexp/kmc_ef/_backup_1910_cola/`): los migra el loop cuando corre el contenedor. Cola: 4 crudo + 4 cont + g4.
  Loops relanzados en primer plano (`kmc_auto_all.sh` con `setsid nohup &` dentro de ssh muere al cerrar).
  Tandas viejas de Serafín empaquetadas en `~/kmc/archivo/{tandas,copias}/*.tar.gz` (`archivar_tandas.sh`, log
  `~/kmc/archivo/archivar.log`); quedan sin tocar `*_ef_t*`, `g-4_grid64_refresco_p*`, `g4_refresco_prueba`.
- **19/10: el fin por NaN (error 2) sigue con el binario corregido.** En el adelanto del crudo corregido, 7 de 153 corridas
  terminadas llegan al tiempo nominal sin tocar el corte y terminan por NaN: todas en log ℓ -2 con log Ξ alto (2, 1.62,
  1.05...), con SoC 0.87-0.97 y E +0.01 a +0.04 V en el último intervalo válido (corte -0.149). Las normales terminan
  por corte en el intervalo que no se imprime. Preguntas para los profes en la sesión del 19/10.
- **21/10: crudo corregido terminado** (3072/3072, solo log ℓ ≥ −2.5; ninguna corrida > 13.4 h). 121 llegan al tiempo
  nominal sin tocar el corte (fin por NaN, SoC = mínimo): log ℓ −2.5…−1.2, log Ξ ≥ −1. Figuras y scripts en
  `grid64_refresco/estado_2110/` (`estado.py` vs viejo/continuo, `crudo.py` 64×64 con no simulados en blanco y tiempo
  nominal en rojo, `cobertura.py` qué se simuló en cada crudo, `fin.py` cómo terminó cada corrida).
- **21/10: resto del 64×64 corregido con checkpoint** (pedido del usuario: log ℓ < −2.5, 16 columnas, 1024 pts, 1 réplica).
  Tandas `grid64_refresco/ckpt/parte_{1..4}.csv` → Serafín `~/kmc/tandas/g-4_grid64_ef_ckpt_p{k}/`. Binario: `~/kmc/ef/`
  (`kmc_ckpt -> ../refresco/kmc_ckpt_ef`; OJO `~/kmc/refresco/kmc_ckpt` es SIN `- J1`). Corren **de fondo con nice 19
  adentro de los contenedores de los 13 g** (433757-60, parte k → 433756+k), sin ocupar lugares de la cola. Relevos en el
  login de Mendieta (`scripts/kmc_largo_relevo.sh`, ahora con `KMC_DIR` y `NICE`), logs
  `autoexp/kmc/g-4/grid64_refresco/ckpt/relevo_p{k}.log`. **Al pedir contenedores nuevos, relanzar los 4 relevos:**
  `NREP=1 KMC_DIR='$HOME/kmc/ef' NICE=19 setsid nohup scripts/kmc_largo_relevo.sh kmc/tandas/g-4_grid64_ef_ckpt_p<k> 64 "<id>" >> <log> 2>&1 < /dev/null &`.
  Lento: log ℓ −3.05 ~22 h, −3.5 ~59 h, −4 ~157 h por corrida (binario viejo; con `- J1` algo más) y con nice 19 menos.
- **22/10: prueba g=+4 con el KMC corregido (433574, binario `kmc_ckpt_ef`, 12 pts × 5 réplicas): el techo NO era el bug.**
  Corregido vs viejo: Δ ≤ 0.02 en 11/12 puntos (punto log Ξ 1.43 / log ℓ −0.50: 0.75 → 0.79); la meseta sigue en 0.79-0.86
  (continuo 0.87-0.97) y el acantilado 0.2-0.3 debajo del continuo. Todas terminan por corte, σ réplicas 0.007. Los 4
  puntos que el loop nuevo (`kmc_ef/g4`) ya midió coinciden (±0.01). `autoexp/kmc/g4/refresco_prueba/comparacion.{py,png,csv}`.
- **22/10: chequeo de los pseudo de `kmc_ef` (pedido del usuario: ver más adelante que no haya mucha diferencia).** Los pseudo
  (cortados por el tope de 8 h, valor por monotonía en ℓ) se corren hasta el final con checkpoint, 1 réplica, aparte de
  los loops (no se cargan en los kmc.json). `autoexp/kmc_ef_pseudo/armar.py <copia de kmc_ef>` arma `tanda_XX.csv` solo
  con los pseudo nuevos → Serafín `~/kmc/tandas/ef_pseudo_ckpt_XX/`, relevo `scripts/kmc_largo_relevo.sh` con `NREP=1
  KMC_DIR='$HOME/kmc/ef' NICE=19`, log `autoexp/kmc_ef_pseudo/relevo_XX.log` en Mendieta. Tanda 01: 49 pts (g -8,-7,-4,
  -3,0,1,4; log ℓ -3.53 y -2.49), step 433758.13 desde 22/10 11:51, relevo a 433759. Tanda 02 (23/10 12:41): 76 pts de
  los 13 g (los de g -6,-5,-2,-1,2,3 + los nuevos del resto), step 433760.23 (rome40), log `relevo_02.log`. Ojo: `kmc_largo.sh`
  arranca todas las corridas a la vez (no respeta `-c`); con nice 19 solo le quita núcleos a la parte 4 del 64×64.
  **Pendiente: otra tanda al final de los loops; relanzar los relevos 01 y 02 con contenedores nuevos.**
- **23/10 12:50: relevo de 433757/58 → contenedores 436791/92** (en cola). `reuse_next` = 436791 en g -8,-4,0,4 y
  436792 en g -7,-3,1 (backup `autoexp/kmc_ef/_backup_2310_relevo/`, script `~/reuse_next_2310.sh` en Mendieta: espera a
  que el loop duerma, kill, edita, `kmc_auto_all.sh`). Relevos de parte 1 / parte 2 / pseudo 01: **sucesores** en el login
  (`bash -c 'while kill -0 <relevo viejo>; ...; exec kmc_largo_relevo.sh ... <nuevo>'`, mismo log) que arrancan recién
  cuando sale el relevo viejo → nunca dos steps sobre la misma tanda. Parte 1 → 436791, parte 2 y pseudo 01 → 436792
  (pseudo 01 pasa antes por 433759). **Falta lo mismo para 433759/60 (vencen 24/10 ~22:00): g -6,-2,2,-5,-1,3, partes
  3 y 4, pseudo 02.**
  Al terminar: `kmc_results` + comparar contra `kmc.json["known"]` de cada pseudo.
- **23/10 17:55: reinicio del login de Mendieta → se cayeron los 13 loops y los 6 relevos** (todo corría ahí; no hay
  `@reboot` en Mendieta). 433759/60 vencieron 24/10 17:08 (no 22:00) y 436791/92 quedaron vacíos desde 24/10 05:34.
  Estado al cortar: 13 g 800/1248, crudo log ℓ < −2.5 193/1024, pseudo 29/125 (`autoexp/kmc_ef_estado/avance.py <copia
  kmc_ef> <copia liviana con res.csv por tanda>` → `avance.png`). **24/10 23:30 relanzado todo en 436791/92**: g -6,-2,2 →
  `reuse_job` 436791 y g -5,-1,3 → 436792 (sin `reuse_next`; backup `autoexp/kmc_ef/_backup_2410_relanzo/`), loops con
  `kmc_auto_all.sh`, relevos (`NREP=1 KMC_DIR='$HOME/kmc/ef' NICE=19`) p1, p3, pseudo 01 → 436791 y p2, p4, pseudo 02 →
  436792. OJO: los nodos rome tienen **64 núcleos**: 7 g × 16 en 436791 y 6 × 16 en 436792 = sobreuso 1.75× / 1.5×
  (tandas más lentas, más cortadas por el tope de 8 h) y el fondo con nice 19 casi no avanza hasta que terminen los loops.
  Ritmo medido 22-23/10 con 4 contenedores: ~4 h por tanda de 4 puntos. 436791/92 vencen 26/10 05:34.
- **26/10 13:00: contenedores nuevos 437055-58** (436791/92 vencieron 26/10 05:34; desde ahí los loops mandaban
  tandas sueltas de 8 h, 4 a la vez). `reuse_job`/`reuse_cores 16`, sin `reuse_next`: 437055 = g -8,-4,0,4 ·
  437056 = g -7,-3,1 · 437057 = g -6,-2,2 · 437058 = g -5,-1,3 (13 × 16 = 208 de 256 núcleos, sin sobreuso).
  Script `~/reuse_2610.sh` en Mendieta, backup `autoexp/kmc_ef/_backup_2610_relanzo/`. Los 10 sueltos en cola
  (436948-68) quedaron con `scontrol hold`: los migra cada loop cuando corre su contenedor (si alguno no migra,
  `scontrol release`); los 4 sueltos que corrían (436941-43, 436947) siguieron normales. Relevos (`NREP=1
  KMC_DIR='$HOME/kmc/ef' NICE=19`): crudo p1 → 437055, p2 → 437056, p3 → 437057, p4 → 437058; pseudo 01 → 437057,
  pseudo 02 → 437058. Estado al relanzar: 13 g 1040/1248 (771 medidos + 269 pseudo, 51 en tandas), crudo
  log ℓ < −2.5 ~196/1024, pseudo ~41/125. Vencen 48 h después de arrancar (ver `squeue`).
- **27/10: manchas cerca del acantilado en g −3…+2 = pseudo bajos** (cortados a 8 h, sobre todo los del sobreuso 24-26/10):
  23 pseudo con 0.1-0.4 donde el continuo da 0.65-0.95 (log ℓ −3.3…−2.3, log Ξ −2.4…−1.8), sin medidos cerca. 19 no habían
  entrado al chequeo. Además, pegado al acantilado el pseudo también sobreestima (en (−2.2, −2.5): 0.80-0.94 vs real 0.35-0.72,
  g −2…+1). En g −8…−4 los medidos bajos en log Ξ ≈ −0.5, log ℓ ≈ −1 son reales (vecinos coinciden). `armar.py` ahora ordena:
  primero los prioritarios (≤ 14 px de un cero medido o valor < 0.5). **Tanda 03 = solo los 81 prioritarios** (de 205 nuevos;
  cubre 22/23 manchas, falta g−3 (83,15) con 0.63) → Serafín `~/kmc/tandas/ef_pseudo_ckpt_03/`, step 437055.15 desde 27/10
  13:55, relevo con **`NICE=10`** (le gana al crudo con 19, cede a los loops), log `autoexp/kmc_ef_pseudo/relevo_03.log`.
  Los otros 124 salen en la próxima `armar.py` (al final de los loops). Ojo `kmc_results`: 2 pseudo terminados (log Ξ 1.43)
  dan SoC 5.92 / 1.47 por las filas basura del fin por NaN (error 2): descartarlos al comparar.
  **Con los contenedores nuevos (437055-58 vencen 28/10 ~14:00-16:20): relanzar también el relevo de pseudo 03 (NICE=10).**
- **28/10 15:40: contenedores nuevos 437631-34** (437055-57 vencieron 28/10 ~14:07; 437058 vence ~16:20). Loops: 11/13
  `LISTO control`; faltan g −2 / g −1 (controles 437552/54 en cola) y g4 (últimos 2 puntos, 437544 en cola) — no se tocaron
  sus `kmc.json`. Estado: crudo log ℓ < −2.5 237/1024 (p1 67, p2 62, p3 54, p4 54), pseudo 85/206 (01 30/49, 02 37/76,
  03 18/81). Relevos (`NREP=1 KMC_DIR='$HOME/kmc/ef'`), ya sin loops que proteger: **crudo `NICE=10`, pseudo `NICE=0`**
  (prioridad a las manchas de pseudo 03). 437631 = p1 + pseudo 03 · 437632 = p2 + pseudo 01 · 437633 = p3 ·
  437634 = p4 + pseudo 02 (sucesores en el login que esperan a que salgan los relevos viejos 1187016/1187088 de 437058).
  Mismos logs de siempre (`autoexp/kmc/g-4/grid64_refresco/ckpt/relevo_p{k}.log`, `autoexp/kmc_ef_pseudo/relevo_0{1,2,3}.log`).
- **30/10: tanda 04 de pseudo = 69 de los 174 que no estaban en ninguna tanda** (con checkpoint corrían 206/380; los 174 son
  los 124 postergados el 27/10 + los pseudo nuevos de los loops hasta el 29/10). Criterio: valor del pseudo < 0.8 (los de la
  meseta, ≥ 0.9, casi no pueden cambiar). `armar.py` sobre la copia de hoy → `tanda_04.csv` filtrada a esos 69; los otros 105
  los arma el próximo `armar.py`. Repartida por la carga de `NICE=0` de cada contenedor en `tanda_04/parte_{a,b,c}.csv`
  (41 / 23 / 5) → Serafín `~/kmc/tandas/ef_pseudo_ckpt_04{a,b,c}/`, relevos `NREP=1 KMC_DIR='$HOME/kmc/ef' NICE=0` en
  437633 / 437632 / 437634 (steps .1 / .2 / .2 desde 30/10 ~13:30), logs `autoexp/kmc_ef_pseudo/relevo_04{a,b,c}.log`.
  **Con los contenedores nuevos (437631/32 vencen 31/10 ~13:05, 437633/34 ~20:20) relanzar también estos 3 relevos.**
  Por qué: en g1 y g−1 el chequeo mostró pseudo errados por 0.2-0.5 junto al acantilado (pozo azul de g−1 en log ℓ −3.3…−2.5,
  log Ξ −2.4…−1.6). Prueba local g1 con los checkpoint: `kmc_ef_estado/g1_corregido.png` (14 pseudo terminados erraban RMS 0.12,
  máx 0.45; el control no lo ve porque está en log ℓ ≥ −2.7). Figuras del día: `kmc_ef_estado/finales.{py,png}` (13 g:
  final | continuo | diferencia), `g-1_detalle.png`. Ojo g4: control 437719 en cola (`reuse_job` viejo 437055).
- **2/11: NODE_FAIL de 437633/34 (31/10 17:07) → relevos caídos ~2 días.** Slurm los reencoló con el mismo ID (volvieron
  1/11 ~02:00, vencen 3/11 ~02:00/02:30) pero los relevos los dieron por terminados y salieron: 34 h con dos nodos vacíos.
  `kmc_largo_relevo.sh` ahora, cuando el contenedor deja de correr, mira si volvió a cola (PENDING/REQUEUED) y lo espera.
  Relanzados 2/11 12:40 los 10 relevos: 437633 = p1, p3 (`NICE=10`) + pseudo 03, 04a (`NICE=0`) · 437634 = p2, p4
  (`NICE=10`) + pseudo 01, 02, 04b, 04c (`NICE=0`). Mismos logs. Estado: 13 g 1248/1248 (868 medidos + 380 pseudo), crudo
  log ℓ < −2.5 325/1024, pseudo 174/275 (+105 sin tanda). Figuras regeneradas: `kmc_ef_estado/{avance,finales}.png`.
  Contenedores nuevos (pedidos por el usuario 2/11): 438392 (sigue a 437633) y 438393 (sigue a 437634); los 10 relevos
  tienen sucesores en el login (`while kill -0 <relevo>; ...; exec kmc_largo_relevo.sh ... <nuevo>`, mismos logs).
- **2/11: SoC 0 "arriba de la frontera" en el crudo = artefacto de la copia liviana.** Con `tail -5` de `datos`, en las corridas
  con fin por NaN (28 de 499 terminadas con checkpoint) las 5 filas son todas basura → `kmc_results` daba 0 (reales 0.71-0.97).
  Copia liviana ahora: `{ grep -vE "inf|nan" datos | tail -5; tail -5 datos; }`. Además `kmc_results.read_datos` corta en el
  primer salto de t (> 3 pasos o hacia atrás): la basura puede traer filas finitas con SoC > 1 (2.13, 5.92, 7.5 en t ~1000).
  Ningún `kmc.json` de los loops tenía valores > 1.
- **2/11: corte en log ℓ = −3 (Maxi: "ese −4 en ele me parece exageradísimo, podríamos cortarlo en −3").** Crudo de g=-4 y
  tandas de pseudo con checkpoint quedan en log ℓ ≥ −3.06 (crudo hasta la columna −3.05, pseudo hasta −3.01). En Serafín:
  `tanda.csv` recortado (original en `tanda_completa.csv`), las 602 corridas de abajo frenadas con SIGTERM (guardaron
  checkpoint, `rc=3`) y sus carpetas en `runs_cortadas/` (también las ya terminadas de abajo). Quedan 163 del crudo
  (p1 35, p2 35, p3 41, p4 52) y 33 pseudo (02: 1, 03: 14, 04a: 13, 04b: 5; 01 y 04c completos). Script
  `cortar_l3.sh` (lo corrió el usuario: el clasificador no me deja frenar corridas). Ojo: `srun` dentro de `bash -s` se
  come el stdin del script → usar `srun ... < /dev/null`. Los mapas/figuras se recortan a log ℓ ≥ −3 (pendiente).
- **2/11: KMC con tope en vez de fin por NaN** (pedido del usuario): `kmc/investigacion_soc0/kmc_ckpt_ef_tope.cpp` = el
  `_ef` en uso + arreglos de `NbinsMax = 4 × Nbins`: la corrida sigue después del tiempo nominal hasta tocar el corte o
  hasta 4× nominal (sin escribir fuera ni NaN); `kmc.out` dice cómo terminó. Checkpoint versión 2 (no lee los de v1).
  Compila con el `acumulador_claude.h` de `kmc/tamano_red/` (el de `investigacion_soc0/` es viejo, sin Guardar/Cargar).
  Prueba de identidad con -DFIXEDSEED contra el viejo en curso. NO desplegado en Serafín.
- **3/11: el login de Mendieta se reinició 2/11 16:26 → murieron los 10 relevos y sus sucesores** (otra vez; no hay `@reboot`).
  437633/34 vencieron 3/11 ~02:00 y desde ahí no corre nada. Relanzados 3/11 ~13:50 (`NREP=1 KMC_DIR='$HOME/kmc/ef'`) los 7
  pendientes, esperando a 438392/93 (en cola, Priority): 438392 = crudo p1, p3 (`NICE=10`) + pseudo 03, 04a (`NICE=0`) ·
  438393 = crudo p2, p4 (`NICE=10`) + pseudo 04b (`NICE=0`). Mismos logs. Estado: crudo log ℓ −3…−2.5 306/384 (p1 79, p2 84,
  p3 74, p4 69 de 96), pseudo 170/185 (01, 02, 04c completos; 03 58/62, 04a 25/33, 04b 13/16) + 105 sin tanda.
  Los 13 g `LISTO control` (copia `kmc_ef_estado/finales_0311/`). Figuras de diapo recortadas a log ℓ ≥ −3:
  `kmc_ef_estado/finales_diapo.py` → `diapo_{mapas,diferencias,corrimiento}.png`, `diapo_resumen.csv`. Corrimiento vs g:
  acantilado Δ log Ξ ≈ 0.106·g (−0.85 en g=−8, +0.38 en g=+4); caída en ℓ −1.46 en g=−8, −0.46 en g=−4, ~0 en g ≥ 0 (no
  satura). Deck de la reunión 4/11: `presentaciones/presentacion9_04_11/`.
- **3/11 tarde: pseudo terminados cargados en los mapas finales (sin tocar `kmc_ef/`).** Liviana de las tandas de pseudo:
  `kmc_ef_estado/liviana_0311/` (170 terminados en log ℓ ≥ −3). **65 de 170 terminaron por NaN sin tocar el corte** (E del
  último intervalo > −0.13 V; error 2) → su SoC es cota, no final (en g=+2, (12,32) log Ξ 1.43 daba 0.788 y empeoraba el
  control 0.011 → 0.022). `kmc_ef_estado/armar_reales.py`: 105 → medidos, 65 → siguen pseudo con max(pseudo, SoC).
  Estados nuevos en `autoexp/kmc_ef_reales/g<g>/` (local y Mendieta) para g −5…+1 y +4 (g ≤ −6, +2, +3 cambian ≤ 0.04 →
  quedan los originales); DIP Mendieta 1185506-13 + `kmc_dip fuse`; `cerrar_reales.py` → control con los mismos puntos y
  copia combinada `kmc_ef_estado/finales_0311_reales/`. Control: g−5 .021→.018, g−4 .041→.035, g−3 .027→.029, g−2 .027→.029,
  g−1 .052→.051, g0 .021→.016, g1 .010→.009, g4 .022→.019. Antes/después (TPS): `pseudo_antes_despues.{py,png,csv}`
  (pozo de g−1 cambia hasta 0.69). Figuras `diapo_*.png` regeneradas desde la copia combinada (las viejas: `*_con_pseudo`).
- **4/11 00:20: Serafín en mantenimiento (`beegfs maint`, los 64 nodos draining/drained)**; 438392/93 en cola, no corre nada desde
  3/11 ~02:00. Estado sin cambios: crudo log ℓ −3…−2.5 306/384, pseudo 170/185. Los 7 relevos siguen vivos en el login de Mendieta.
  Resumen para la reunión: `presentaciones/preliminar_maxi_conicet/README.md`.
- **4/11 12:42: binario con tope desplegado SOLO para los "verdes" del crudo g=-4.** Prueba de identidad local (-DFIXEDSEED,
  log Ξ 0 / log ℓ 0, fin por corte): `datos` con el mismo md5 que `kmc_ckpt_ef`. Serafín `~/kmc/tope/kmc_ckpt` (fuente
  `kmc_ckpt_ef_tope.cpp` + `acumulador_claude.h` de `tamano_red/`, gcc/12.3.0; tiene el `KMC_VMD`). Lo de `ef/` y `refresco/`
  no se tocó. Verdes = corridas del crudo que terminaron por el límite del arreglo (fin por NaN) y quedaron bajas: unión de
  SoC < 0.85 en log Ξ ≥ 0, log ℓ −3…−1 (15) y > 0.1 debajo de la mediana de vecinos normales (14) → 18 puntos.
  `autoexp/kmc/g-4/grid64_refresco/verdes_tope/{tanda,antes}.csv` → Serafín `~/kmc/tandas/g-4_verdes_tope/`, relevo en el
  login de Mendieta (`NREP=1 KMC_DIR='$HOME/kmc/tope' NICE=0`, contenedor 438393, log `.../verdes_tope/relevo.log`).
  `kmc.out` dice "fin por corte en el bin N" o "fin por tope". Al terminar: `kmc_results` y comparar con `antes.csv`.
- **8/11 02:30: pseudo terminados todos + tanda con tope (`kmc_ef_pseudo/tope_01/`).** Las 6 tandas de pseudo con
  checkpoint terminaron (03: 6/11, 04b: 6/11, 04a: 7/11): 185/185 en log ℓ ≥ −3. Liviana `kmc_ef_estado/liviana_0811/` y de
  todas las corridas de los loops `kmc_ef_estado/liviana_loops_0811/` (5474 corridas; bajadas por stream, sin archivos en
  el cluster). Los 18 verdes de g=−4 con tope terminaron 18/18 "fin por corte" (7/11).
  **El criterio "E de la última fila > −0.13 V = fin por NaN" (de `armar_reales.py`, 3/11) está MAL**: el último bin
  muchas veces no se imprime, así que la última E impresa queda arriba del corte aunque la corrida cortó. Criterio bueno:
  índice del último bin = t_última / paso − 0.5 (paso = nominal / 200, `GrabaDif` escribe `TiempoMedio`); **≥ 198 = llegó al
  nominal = cota**, 196-198 = dudoso. Con eso: pseudo 18 cota + 5 dudosos de 185 (con E daban 70; el 3/11 eran "65" →
  ~47 que quedaron como pseudo eran medidos de verdad: corregir `armar_reales.py` antes de rehacer los mapas). Loops:
  85 de 3899 corridas terminadas llegaron al nominal (E daba 1572); de los 848 medidos en log ℓ ≥ −3: 793 limpios, 38 con
  alguna réplica en el nominal (la mediana de las buenas cambia ≤ 0.03), **17 sin ninguna réplica limpia** (todos en la meseta,
  0.83-0.99). Lista: `kmc_ef_estado/medidos_fin_nan_0811.csv` (55 filas).
  Tanda con tope: se lanzó con las 70 del criterio viejo → Serafín `~/kmc/tandas/ef_pseudo_tope_01/`, relevo en el login de
  Mendieta (`NREP=1 KMC_DIR='$HOME/kmc/tope' NICE=0`, 64 núcleos, "438393 439038", log
  `autoexp/kmc_ef_pseudo/relevo_tope_01.log`): corrió en 438393 (vence 8/11 04:28) y sigue en 439038 (pedido 8/11,
  `--test-only` estimaba inicio 12/11). **ANTES de que arranque 439038:** cambiar `tanda.csv` por `tope_01/tanda_recortada.csv`
  (40 = 23 pseudo + 17 medidos, `recortada_antes.csv`) y mover a `runs_cortadas/` las 47 de `tope_01/sobran.txt` (si
  no, el relevo las cuenta en `pendientes` y las 47 gastan el nodo). Las 17 de los medidos no tienen carpeta: arrancan solas.
  Quedan además 89 pseudo de meseta (≥ 0.8) que nunca entraron en una tanda (baja prioridad).
- **9/11: tanda con tope recortada antes de que arranque 439038** (estimado 10/11 12:00): en Serafín
  `ef_pseudo_tope_01/tanda.csv` = `tanda_recortada.csv` (40 = 23 pseudo con carpeta + 17 medidos sin carpeta), la de 70
  guardada en `tanda_completa_70.csv`, las 47 de `sobran.txt` en `runs_cortadas/`. El relevo (login Mendieta) relee
  `tanda.csv` en cada chequeo: no hizo falta relanzarlo.
  **Crudo g=−4 completo en log ℓ ≥ −3**: p1–p4 384/384 `rc=0` (terminaron 6–7/11) + 18 verdes con tope. Liviana
  `kmc_ef_estado/liviana_0911/` (con `res.csv`/`corridas.csv` por tanda). `crudo_actual.py` ahora toma
  `g-4_verdes_tope/res.csv` y acepta log ℓ mínimo → `crudo_actual_l-3.png`: 3392/3392, RMS vs continuo 0.206, **167
  puntos todavía "llegaron al nominal" (cota)**, todos en la meseta (log ℓ ≲ −0.8, log Ξ ≳ −1). Los 18 verdes con tope subieron
  +0.10…+0.49 (mediana +0.20) respecto del valor al nominal → las 167 cotas subestiman: candidatas a otra tanda con tope.
  13 g: sin cambios desde los mapas "reales" del 3/11 (`diapo_mapas.png`); sigue pendiente corregir el criterio de
  `armar_reales.py` (~47 pseudo que eran medidos) y rehacer mapas.
- **9/11 tarde: 13 g rehechos con el criterio de fin corregido.** `armar_reales.py` usa el índice del último bin
  (k ≥ 198 cota, k = 197 dudoso → cota; k ≤ 196 medido): de 185 pseudo terminados 163 → medidos, 22 cotas (3/11: 105/65).
  Estados en `autoexp/kmc_ef_reales_0911/g<g>/` (local y Mendieta), DIP Mendieta 1186275-87 (`dipr3_g*`, ~7 min c/u),
  `kmc_dip fuse`, `cerrar_reales.py` con base `finales_0311_reales/` (la de `finales/` no tiene `resultados_control.csv`
  en todos los g) → `kmc_ef_estado/finales_0911_reales/`. Control 3/11 → 9/11: g−8 .030→.031, g−7 .048→.049,
  g−6 .028→.028, g−5 .018→.016, g−4 .035→.040, g−3 .029→.028, g−2 .029→.027, g−1 .051→.051, g0 .016→.018, g1 .009→.010,
  g2 .011→.013, g3 .013→.012, g4 .019→.019 (cambios chicos y para los dos lados; corrimiento vs g igual). Figuras
  `diapo_*.png` regeneradas (las del 3/11: `diapo_*_0311.*`). Imagen de todo lo terminado: `estado_terminado.py` →
  `kmc_ef_estado/estado_terminado.png` (13 mapas + crudo g=−4 + corrimiento + tabla de control).
- **9/11: megaimagen para los directores** (`kmc_ef_estado/megaimagen.py` → `megaimagen.png`, pedido: "resultado y
  comparación, puntos simulados y no mucho más"): arriba 13 g × (continuo | KMC reconstruido con sus 96 puntos | KMC −
  continuo); abajo g=−4 crudo 64×64 (3456 simulaciones, con los verdes con tope) | reconstrucción con 96 puntos |
  reconstrucción − crudo (RMS 0.087) y barras de error medio |reconstruido − simulado| por g en 385 puntos KMC no usados (0.006–0.032;
  reemplazó al corrimiento vs g por pedido del usuario). Sin tablas ni
  control. Lee `finales_0911_reales/`, `liviana_0911/` y `diapo_resumen.csv`. **Borrador**: regenerar cuando entren los
  resultados de 439038 (tope, 40 puntos de meseta). Chequeo de g=−4 (.035 → .040): solo cambió un dato ((25,21) 0.78 →
  0.99); el RMS sube por 3 puntos de control de la franja de Ξ alto (log Ξ 1.8–1.95) que ya subestimaba: variación de la
  reconstrucción en el borde, no del criterio.
- **9/11: mancha de la reconstrucción en g=−4 = punto (12,53)** (log Ξ 1.43, log ℓ −1.50): figuraba como medido 0.848 pero
  es cota (única réplica llegó al nominal, `todas_nan` en `medidos_fin_nan_0811.csv`; ojo: `medidos_cota_0811.csv` es del
  criterio viejo, ~330 filas, no usar). Crudo alrededor 0.88–0.98. Pasado a pseudo en `kmc_ef_reales_0911/g-4/kmc.json`
  (copia previa `kmc_antes_12_53.json`), DIP 1186295 → reconstrucción en el punto 0.848 → 0.979, control g−4
  .040 → .0225 (33 dB). Megaimagen regenerada. **Mismo caso en g−3 (12,53) = 0.829 (mancha visible)**, g−2 (12,53) 0.903,
  y más suaves g−6/−1/0 (12,53); NO tocados.
  **PENDIENTE (decidido 9/11: una sola pasada, no parchar g por g):** cuando termine 439038 (tope, 40 corridas, inicio
  estimado 10/11 ~19:00) → bajar resultados, cargar en los 13 g (17 medidos-cota + pseudo de la tanda → medidos reales; lo
  que siga en el tope queda cota), DIP solo de los g que cambian, `kmc_dip fuse`, `cerrar_reales`, `finales_diapo`,
  `megaimagen.py` → esa es la imagen final para los directores. Opción: dejar la pasada en un script de cierre.
  Fuera de alcance: 89 pseudo de meseta sin tanda y las 167 cotas del crudo g=−4 (quedan como cota).
- **15/11: pasada de cierre hecha con la tanda con tope (439038).** 40/40 terminadas (12/11 17:38 → 14/11 17:15; el login de
  Mendieta se reinició 12/11 18:53 pero los steps siguieron): 37 "fin por corte" (4 con `estado.txt` en `rc=corriendo` que
  `kmc.out` da por terminadas → corregidas a `rc=0` en la liviana) + 3 `rc=124` a ~49 h, todas (25,21) log Ξ 0.82 / log ℓ −3.01,
  g −1/+1/+2, SoC 0.73/0.89/0.94 → siguen cota. Liviana `kmc_ef_estado/liviana_1511/ef_pseudo_tope_01/`.
  `kmc_ef_estado/cargar_tope.py` (con tope NO se usa el criterio del último bin: hay cortes a 1.06 × nominal; vale `kmc.out`)
  → `kmc_ef_reales_1511/` (+ `cambios.csv`); DIP Mendieta 1188489-99 (`dipt_g*`, 11 g: todos menos +1, que no cambió, y +4);
  `kmc_dip fuse`; `cerrar_reales` con base `finales_0911_reales/` → `kmc_ef_estado/finales_1511_reales/`. Control 9/11 → 15/11:
  **g−3 .028→.019 (la mancha de (12,53), ahora medido 0.964)**, g−2 .027→.025, g0 .018→.018, resto ±0.001. `diapo_*` y
  `megaimagen.png` regenerados (las del 9/11 quedan como `*_0911.*`). megaimagen se corre con `PYTHONPATH=.` desde la raíz.
  Esta es la imagen final para los directores. Siguen fuera: 89 pseudo de meseta sin tanda y 167 cotas del crudo g=−4.
- **15/12: re-simulación de los 13 g con `KMC-Galvanostatic-afectados.cpp` (Maxi, 14/12: 2da capa de tasas).**
  El diff de Maxi parte exacto de `kmc_ckpt_ef_tope.cpp` (= `master:simulacion/`), así que el único cambio físico
  respecto de `kmc_ef` es la 2da capa (además: semilla con pid, bins sin eventos, Fenwick rehecho por bin, potencial
  con fórmula cerrada = Brent a 1e-13, checkpoint v3). Fuente + diffs en `autoexp/kmc_afectados/` (el informe PDF es
  "confidencial": no al GitHub). Local: log Ξ 0 / log ℓ 0 / g −4 → 0.300/0.295 (viejo 0.310/0.310), misma velocidad;
  en log ℓ −2/−1.5 ~15–25 % más lento (38 sitios por salto vs 12). Serafín: `~/kmc/afectados/` (`kmc_ckpt` =
  `kmc_fast`, gcc/12.3.0 -O3; con `KMC_SEED=1` da las mismas filas que el local). No se tocaron `ef/`, `tope/`, `refresco/`.
  Tandas: `autoexp/kmc_afectados/armar_tandas.py` → `parte_{1..4}.csv` = mismos puntos de `kmc_ef_reales_1511` en
  log ℓ ≥ −3 (1112) + control (416); nrep 2 (1 si log ℓ < −2.5); 2905 corridas, ~14 mil núcleo-h estimadas (modelo
  conservador); orden: log ℓ ≥ −2 primero (de corta a larga), después log ℓ < −2 (de larga a corta). Debajo de
  log ℓ −3 (136 pts) quedan los valores viejos como borde. `slurm/kmc/kmc_largo.sh` ahora acepta columna `nrep` y
  `MAXJOBS` (default 0 = como antes); `slurm/kmc/kmc_afectados.slurm` = nodo entero que corre `kmc_largo.sh` en 1+
  carpetas (MAXJOBS = 64 / carpetas, SYNC 1800 s, /scratch). Serafín `~/kmc/tandas/afectados/p{1..4}/`,
  jobs: turno 1 = 450361-64 (af_p1..4, inicio estimado 16/12 17:52), turno 2 = 450365 (p1+p2, afterany 450361:62)
  y 450366 (p3+p4, afterany 450363:64), en `jobs.txt`. Simulación: log ℓ ≥ −2 listo ~13 h después del arranque;
  al fin del turno 1 quedan ~110–130 corridas lentas (máx ~37 h más). Si algo queda tras el turno 2: reenviar
  `sbatch -J af_t3 ~/kmc/afectados/kmc_afectados.slurm p1 p2` (retoma de checkpoint).
  **Al terminar:** copia liviana por stream, `kmc_results` por parte, estados `autoexp/kmc_afectados/g<g>/kmc.json` (copia
  de `kmc_ef_reales_1511` con `known` nuevo en log ℓ ≥ −3; cota si `kmc.out` dice "fin por tope"), DIP Mendieta,
  `kmc_dip fuse`, control con los 416 re-simulados, y comparar nuevo vs viejo (punto a punto, mapas, corrimiento vs g,
  megaimagen).
- **16/12: avance de la re-simulación con la 2da capa.** El turno 1 arrancó 16/12 05:15–05:40 (no 17:52). A las 13:00
  iban 2186/2905 terminadas, todas con "fin por corte" y sin NaN; lo de log ℓ ≥ −2 está casi completo en los 13 g.
  Comparación preliminar con los 1093 puntos que tienen todas sus réplicas
  (`autoexp/kmc_afectados/avance_1612/`: `comparar.py`, liviana, `comparacion.csv`, `avance_{mapas,resumen}.png`,
  `resumen.txt`): **cambia poco**. Sin contar la zona de SoC 0, nuevo − KMC viejo da mediana −0.002 y |Δ| mediana
  0.005, contra un σ entre réplicas de 0.010. El corrimiento chico depende de g: −0.004…−0.007 en g −8…−2, ~0 en g ≥ −1.
  Los mayores (−0.09…−0.1) son 3 puntos base pegados al acantilado en g −8/−7 y puntos de control de la franja de
  log Ξ alto. **Bug del lector a arreglar antes de la pasada final:** `kmc_results.read_datos` corta en el "primer
  salto de t" y en log ℓ ≥ 1.8 el tiempo impreso con 6 decimales da pasos 0/1e-6. Recorta filas válidas en 58 corridas
  y pierde ~0.035 de SoC (mapas viejos incluidos). Con el binario con tope no hay basura de NaN: alcanza con la última
  fila finita si `kmc.out` dice "fin por corte".
  Estudio de hilos: `slurm/kmc/kmc_hilos.slurm` (en Serafín `~/kmc/hilos/`), job 450575 en `short`, en cola por
  `AssocMaxJobsLimit` hasta que termine el turno 1 (~18/12 05:15).
