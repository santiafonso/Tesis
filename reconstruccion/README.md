# `reconstruccion/`: de pocos puntos KMC al mapa entero

Decide **qué puntos simular**, de a tandas, lee lo que devuelve el KMC y **reconstruye el diagrama
de fases completo** (128×128 en log Ξ, log ℓ ∈ [−4, 2]). Después mide el error con puntos de
control que no se usaron. En la tesis se usaron 96 puntos por `g` para los 13 valores entre −8 y +4.

## El método, en tres pasos

1. **Elegir puntos** (`kmc_planner.py next`): primero una grilla gruesa de 6×5, después bisección
   sobre el acantilado (la frontera donde el SoC cae a 0) y al final relleno donde la validación
   cruzada dice que la reconstrucción más se equivoca.
2. **Interpolar con TPS** (`interp.py`): thin-plate splines por separado a cada lado del acantilado,
   una rampa alineada con el borde, monotonía y cotas, y respetando los puntos medidos.
3. **Fusionar con DIP** (`kmc_dip.py`, `fuse.py`): la TPS cerca del acantilado y el DIP
   ([`../dip/`](../dip/)) en la zona suave. Se corren 2 semillas de DIP y queda la mejor, con una
   guarda: si el DIP no reproduce los puntos medidos, queda solo la TPS.

Las corridas que no terminaron dentro del tope ("pseudo") entran como **cota inferior**, no como valor.

## Archivos

| Archivo | Qué hace |
|---|---|
| `kmc_planner.py` | El planificador. `init` / `next` (próxima tanda → `tanda.csv`) / `add` (cargar resultados) / `reconstruct` (TPS) / `simulate` (prueba de punta a punta contra el continuo). Todo el estado vive en un `kmc.json`. |
| `sampling.py` | Las estrategias de muestreo que usa el planificador. |
| `interp.py` | La reconstrucción TPS (y los otros métodos que se probaron). |
| `kmc_results.py` | Lee la carpeta de una tanda (`runs/*/estado.txt` + `datos-*.dat`) y da el SoC final por punto: mediana de las réplicas, cota si no terminó, sin las filas basura. |
| `kmc_dip.py` | `prepare` arma la entrada del DIP. `fuse` junta TPS y DIP → `final.npy` / `final.png`. |
| `fuse.py` | La fusión TPS + DIP por distancia al acantilado. |
| `kmc_control.py` | `pick` sortea los puntos de control (3/4 en zonas difíciles, 1/4 al azar) y `eval` calcula el RMS contra el mapa final. |
| `kmc_grid.py` | El mapa denso ("crudo"): arma una grilla de N×N en partes para el cluster (`tandas`) y junta el mapa (`mapa`). |
| `kmc_auto.py` | El loop automático, uno por `g`: pide la tanda, la manda al cluster por ssh, espera, carga los resultados y repite. Al llegar al presupuesto corre el DIP y el control. Tiene cableados los hosts del CCAD. |
| `kmc_plot.py`, `kmc_plot_tandas.py` | Figuras del estado y del avance por tanda. |
| `oracle.py`, `trial.py`, `eval.py` | Banco de pruebas contra el modelo continuo, sin KMC: el método solo ve la imagen a través de `oracle.query()` (que cuenta el presupuesto), y `eval` da el PSNR. |
| `cluster/kmc_dip.slurm` | El DIP de la reconstrucción en Mendieta (GPU), una corrida por semilla. |
| `cluster/kmc_auto_all.sh`, `cluster/kmc_relevo.sh` | Lanzan y relevan los loops de los 13 `g`. |

## Prueba rápida (sin KMC, segundos)

Necesita el mapa del continuo en `results/phase_diagram_g/g-2.0/sim_128.png` (se genera con
[`../simulacion/continuo/`](../simulacion/continuo/)):

```bash
python -m reconstruccion.kmc_planner simulate --g -2.0 --sigma 0.0
# g=-2.0 sigma=0: 64 puntos en 10 tandas [30, 4, 4, 4, 4, 4, 4, 4, 4, 2] -> PSNR 39.36 dB
```

## Con KMC real

```bash
python -m reconstruccion.kmc_planner init --state g-4/kmc.json --budget 96 --sigma 0.005
python -m reconstruccion.kmc_planner next --state g-4/kmc.json          # -> tanda_01.csv
#   correr la tanda con simulacion/cluster/kmc_tanda.slurm y traer la carpeta
python -m reconstruccion.kmc_results <carpeta de la tanda> --out resultados.csv
python -m reconstruccion.kmc_planner add  --state g-4/kmc.json --monotone resultados.csv
#   ...repetir next / correr / add hasta que diga "presupuesto completo"
python -m reconstruccion.kmc_dip prepare --state g-4/kmc.json --out g-4/dip
sbatch --export=ALL,DIPDIR=g-4/dip reconstruccion/cluster/kmc_dip.slurm  # en el cluster con GPU
python -m reconstruccion.kmc_dip fuse    --state g-4/kmc.json --out g-4/dip   # -> g-4/dip/final.png
```

`--sigma` es el ruido entre réplicas del KMC (medido: 0,003 a 0,014; más alto con g = −4) y fija los
umbrales del muestreo y de la fusión.

## Resultados

- Contra el continuo, sin ruido y con 64 puntos: 40,2 dB de media en 9 valores de `g`, sin DIP.
- KMC real, 13 `g` × 96 puntos: RMS en los puntos de control (~30 por `g`, no usados para reconstruir)
  entre 0,010 (g = +1) y 0,051 (g = −1).

Los estados de cada `g`, las tandas y las figuras están en el branch `autoexp` (`autoexp/kmc*/`).
