# `simulacion/`: el KMC galvanostático

Monte Carlo cinético de intercalación en condiciones galvanostáticas, sobre una red de
40×20×40 sitios: la superficie es el plano x·z (40×40, por donde entran los iones) y la profundidad
es el eje y (20). Cada corrida es un punto (log Ξ, log ℓ, g): carga a corriente constante hasta
que el potencial toca el corte, y el SoC en ese momento es el valor del diagrama de fases en ese punto.

**`KMC-Galvanostatic.cpp` es la versión más nueva**, la que se usó para los 13 mapas de `g` y el
mapa denso de `g = −4`. Tiene los arreglos y agregados que se detallan más abajo.

## Archivos

| Archivo | Qué es |
|---|---|
| `KMC-Galvanostatic.cpp` | El KMC. Un solo archivo, OpenMP. |
| `acumulador.h` | Árbol de Fenwick para las sumas de tasas (búsqueda y actualización O(log N)). También guarda y carga su estado para el checkpoint. |
| `CS-40x20x40.xyz` | La red. El KMC la lee al arrancar desde la carpeta actual, así que tiene que estar ahí. |
| `generar_red.py` | Genera `CS-<Nx>x<Ny>x<Nx>.xyz` para otros tamaños (para 40×20×40 da exactamente el archivo de arriba). |
| `tamano_red/kmc_tam.cpp` | El mismo KMC con el tamaño de red como parámetro de compilación, para el estudio de tamaño finito (Fig. 10 del paper). |
| `cluster/` | Cómo se corrió en los clusters del CCAD (tandas, contenedores, corridas largas con checkpoint). |
| `continuo/` | El modelo continuo (`galpynostatic`) que genera el mapa de referencia con el que se compara el KMC. |

## Compilar y correr

```bash
g++ -O3 -fopenmp KMC-Galvanostatic.cpp -o kmc
./kmc <log Ξ> <log ℓ> <réplica> [g]        # g por defecto: -4
OMP_NUM_THREADS=1 ./kmc 0 -1 1 -4          # ejemplo; necesita CS-40x20x40.xyz en la carpeta
```

- Los dos primeros argumentos son **logaritmos** (log10 Ξ y log10 ℓ). La réplica es solo un número que
  va al nombre del archivo de salida.
- Usamos **1 hilo por corrida** y muchas corridas en paralelo. Con 8 o 16 hilos OpenMP una corrida
  sale solo un 5 % más rápida, y las flags `-march=native -flto -funroll-loops` no cambian nada.
- La semilla es `srand(time(0))`: dos réplicas lanzadas en el mismo segundo salen iguales. Los scripts
  del cluster lanzan de a una por segundo. Con `-DFIXEDSEED` la semilla es fija (para comparar versiones).

| Variable de entorno | Efecto |
|---|---|
| `KMC_CKPT=1` | Checkpoint: guarda el estado completo en `ckpt-*.bin` cada `KMC_CKPT_EVERY` segundos (600 por defecto) y al recibir SIGTERM (sale con rc 3). Relanzar en la misma carpeta retoma la corrida con la misma trayectoria, bit a bit. Al terminar, el archivo se borra. |
| `KMC_VMD=1` | Graba la configuración de la red en `vmd-*.xyz` para VMD. Viene apagado porque cada archivo pesa entre 80 y 180 MB. |

**Salida**

- `datos-40x20x40-xi<log Ξ>-el<log ℓ>-g<g>-<réplica>.dat`: columnas `SoC E[V] Tiempo logChi logEle`,
  una fila por intervalo de tiempo (200 intervalos por tiempo nominal). El SoC del punto es el de la
  última fila válida.
- `parametros.dat`: los parámetros derivados de esa corrida.
- Por stderr dice cómo terminó: `fin por corte en el bin N` o `fin por tope`.

## Qué cambió respecto del código del grupo

Se parte de la versión optimizada del grupo (Fenwick, tasas incrementales, `potencial()` perezoso,
sin clusters). Encima de esa versión:

1. **Refresco de la superficie** (`RefrescarSuperficie()`, se llama cada vez que se recalcula `mui`).
   Las tasas de adsorción y desorción de **todos** los sitios de superficie dependen de `mui`, pero
   antes solo se actualizaban las del sitio tocado y sus vecinos. Las demás quedaban congeladas con
   el `mui` del arranque, que se resuelve con la superficie vacía (E ≈ +0,35 V). Con Ξ alto eso casi
   no adsorbía, y salía **SoC ≈ 0 en la esquina de arriba a la izquierda del diagrama** (log Ξ alto,
   log ℓ bajo). Con el arreglo, esa zona carga normal (0,00 → 0,97; el continuo da 0,99), y en los
   puntos normales casi no cambia nada. Cuesta entre 2 y 20 veces más tiempo por corrida.
   La versión sin optimizar tiene la misma lógica, pero ahí las tasas quedaban congeladas con
   `mui = 0` y por eso no se notaba.
2. **`− J1` en el salto de difusión**: `dE = CalcularEf(i, jv) − J1 − Esitio`, para no contar como
   vecino al propio ion que salta.
3. **Tope en vez de NaN**: los arreglos de intervalos eran de exactamente el tiempo nominal. Si la
   corrida lo pasaba sin tocar el corte, escribía fuera del arreglo, `mui` terminaba en NaN y la
   corrida salía como si hubiera llegado al corte. Ahora los arreglos llegan a 4 veces el nominal
   (`TOPE_NOMINAL`): la corrida sigue hasta tocar el corte o hasta ese tope, y dice cuál de las dos pasó.
4. **Checkpoint** (`KMC_CKPT=1`, arriba).
5. **`g` como cuarto argumento** (antes estaba fijo en el código).

### Problemas conocidos, sin arreglar

- **Segundos vecinos con g ≠ 0**: la tasa de un salto i→j depende de los vecinos de j, pero al cambiar
  un sitio solo se recalculan él y sus primeros vecinos. Con g = −4 queda vieja alrededor del 13 % de las
  tasas de difusión. El efecto medido es chico: el SoC final baja 0,01 o menos.
- **Superficie 100 % llena** (g < 0 con Ξ alto): `potencial()` no encuentra raíz, `mui` queda en NaN
  y la corrida sale como si hubiera tocado el corte (también en esta versión).
- Menores: los intervalos promedian por evento y no por tiempo, `muoff` es 0,149 y no 0,15, y la
  condición de Brent está mal escrita (solo afecta la velocidad).

## Otro tamaño de red (`tamano_red/`)

`kmc_tam.cpp` es la versión con los arreglos 1, 2, 4 y 5 (no tiene el tope), con el tamaño de red
definido al compilar y una semilla distinta por proceso (`time ^ getpid`):

```bash
g++ -O3 -fopenmp -DNX=60 -DNY=40 tamano_red/kmc_tam.cpp -o kmc_60x40x60   # superficie 60×60, profundidad 40
python generar_red.py 60 40                                                 # -> CS-60x40x60.xyz
```

Ojo: la C-rate depende de Ly² y la corriente del área Lx·Lz, así que cambiar Ny cambia la C-rate
efectiva para el mismo (Ξ, ℓ). La prueba 60×20×60 en (−0,19; 0,2) dio SoC 0,424 (el paper da ≈ 0,41).

## En el cluster (`cluster/`)

Así se corrieron las tandas en Serafín (CCAD). Los scripts esperan los binarios en `$KMC_DIR`
(`~/kmc` por defecto) junto con `CS-40x20x40.xyz`: `kmc_fast` (compilado sin nada) para las tandas y
`kmc_ckpt` (el mismo fuente) para las corridas largas con checkpoint.

| Script | Qué hace |
|---|---|
| `kmc_tanda.slurm` | Corre una tanda (`tanda.csv`: `row,col,logxi,logell,xi,ell[,g]`) en un nodo: 1 núcleo por corrida, réplicas para llenar el nodo, tope por corrida. Deja `runs/r<row>_c<col>_k<rep>/` con los `datos-*.dat` y un `estado.txt` con el código de salida (0 = terminó, 124 = cortada por el tope). Trabaja en el `/scratch` del nodo y copia al home solo lo necesario. |
| `contenedor.slurm` | Reserva un nodo entero por 48 h. Las tandas corren adentro como steps, así se hace la cola una sola vez. |
| `kmc_largo.sh` | Corridas largas con checkpoint, sin tope total: corren hasta que vence el contenedor y la próxima vez retoman. |
| `kmc_largo_relevo.sh` | Corre en el login y pasa una tanda larga de un contenedor al siguiente. |
| `grid64_relevo.sh`, `grid64_resto.sh` | Lo mismo para el mapa denso 64×64 de g = −4 (4 partes, una por nodo). |

Los resultados se leen con `python -m reconstruccion.kmc_results <carpeta de la tanda>`
(ver [`../reconstruccion/`](../reconstruccion/)).

## Modelo continuo (`continuo/`)

`phase_diagram.py` genera SoC_max(log Ξ, log ℓ) con `galpynostatic` (log Ξ ∈ [−4, 2], log ℓ ∈ [−4, 2]):

```bash
G=-4 VCUT=-0.15 NUM_XI=128 NUM_ELL=128 python simulacion/continuo/phase_diagram.py
```

`phase_diagram_g.slurm` hace un mapa por cada `g` y `gen_phase_diagram_g_local.sh` es lo mismo en
local. A 128×128 tarda unos 70 min por mapa.

> **Ojo al comparar con el KMC al mismo `g`:** `galpynostatic` centra la isoterma de Frumkin en 0 V a
> media carga, y el KMC la deja en −g·kT/2e ≈ −12,8 mV·g. Con el mismo corte, el acantilado del
> continuo queda corrido. Para compararlos con la misma referencia, correr el continuo con
> `VCUT = −0,149 + 0,01284·g`.
