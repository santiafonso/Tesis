# `dip/`: Deep Image Prior

Deep Image Prior completa una imagen de la que se conocen pocos píxeles sin entrenar con
datos: una red encoder-decoder (`skip`) parte de ruido fijo y se ajusta **solo a los píxeles
observados** (MSE). La estructura de la red hace de regularizador y rellena el resto. Acá la
imagen es el diagrama de fases y los píxeles observados son los puntos simulados.

## Qué hay en la carpeta

| Ruta | Qué es |
|---|---|
| `restoration.py`, `metrics.py`, `frontier_mask.py`, `sample_points.py`, `synthetic_targets.py` | **Nuestro código** (detalle abajo). |
| `models/`, `utils/`, `notebooks/` | El código original de [deep-image-prior](https://github.com/DmitryUlyanov/deep-image-prior) (arquitecturas, helpers y los notebooks de cada figura del paper). No se modifica. Los notebooks se corren con `dip/` como carpeta actual. |
| `data/` | Imágenes de entrada: las del paper original y las nuestras en `data/restoration/` (mapas del continuo, máscaras, objetivos sintéticos). |
| `cluster/` | Los jobs SLURM principales: una corrida, el barrido de fracción de máscara y los experimentos de frontera y de `g`. |
| `experimentos/` | Experimentos exploratorios: `analisis/` (scripts de cada análisis) y `slurm/` (sus jobs). Quedan como registro. |
| `Dockerfile`, `environment.yml` | El entorno del repo original (PyTorch 0.4). Nosotros usamos un venv con PyTorch moderno y `requirements.txt`. |

En la tesis, el DIP se usa como parte de la reconstrucción con KMC real
(ver [`../reconstruccion/`](../reconstruccion/), `kmc_dip.py`). Esa receta corre `dip.restoration`
con una máscara fija (`MASK_PATH`) armada a partir de los puntos simulados.

Todo se corre **como módulo desde la raíz del repo**:

```bash
./venv/bin/python -m dip.restoration
./venv/bin/python -m dip.sample_points
./venv/bin/python -m dip.frontier_mask
```

El mapa del continuo que se usa como imagen "verdadera" en los barridos se genera con
`simulacion/continuo/phase_diagram.py` (ver [`../simulacion/`](../simulacion/)).

## Módulos

| Módulo | Qué hace | Reemplaza a |
|---|---|---|
| `restoration` | Runner de inpainting DIP (gris o RGB) sobre una imagen con máscara Bernoulli. Máscara → red `skip` → MSE sólo sobre pixeles observados → backtracking por caída de PSNR. Guarda snapshots, `metrics.csv`, figuras anotadas. | `restoration.py`, `restorationGRIS.py`, `restorationRGB.py` |
| `metrics` | PSNR / SSIM / MAE + mapa `|error|`. Wrappers finos sobre `skimage.metrics` y numpy. | (estaba inline en `restorationGRIS.py`) |
| `synthetic_targets` | Genera imágenes sintéticas de prueba (gaussianas, Rosenbrock, etc.) en `data/restoration/synthetic/`. | (nuevo) |
| `sample_points` | Elige un subconjunto disperso de puntos (ξ, ℓ) de la grilla del diagrama de fases para correr KMC real. | `sample_sparse_points.py` |
| `frontier_mask` | Genera máscaras de pixeles observados **no uniformes** (frontera / frontier_mix / spread / uniform), anidadas en varios %, para el experimento "puntos sobre la frontera de fase vs no". Se consumen desde `dip.restoration` con `MASK_PATH`. | (nuevo) |

## `dip.restoration` — variables de entorno

Todas opcionales, con defaults sanos en el script:

| Var | Default | Descripción |
|---|---|---|
| `IMAGE_PATH` | `./dip/data/restoration/mapa_suave.png` | Imagen de entrada. |
| `OUTPUT_DIR` | `results/dip` | Carpeta de salida. |
| `N_CHANNELS` | `0` (inferir) | `1` = gris, `3` = RGB, `0` = según la imagen. |
| `MASK_FRAC` | `0.50` | Fracción **NO** observada (enmascarada). |
| `NUM_ITER` | `11000` | Iteraciones de optimización. |
| `LR` | `0.001` | Learning rate (Adam). |
| `REG_NOISE_STD` | `0.03` | Ruido de regularización sobre el input. Bajar a `~0.01` ayuda a fijar frentes de fase abruptos (mapas con `g` negativo). |
| `SHOW_EVERY` | `100` | Cada cuántas iter se loguea métrica (CSV + curva PSNR). |
| `SNAPSHOT_EVERY` | `=SHOW_EVERY` | Cada cuántas iter se vuelca un PNG a `snapshots/`. Subilo (p. ej. `1000`) para no llenar la carpeta de frames casi iguales. |
| `PSNR_DROP_TOL` | `-5.0` | Caída de PSNR_masked [dB] respecto de su media móvil que dispara el backtracking. **Más negativo = menos agresivo**; usar `-8`/`-10` en mapas con frente abrupto. |
| `MAX_FALLBACKS` | `3` | Rollbacks seguidos permitidos antes de aceptar el estado y seguir. Evita que un checkpoint malo deje la corrida en un bucle de rollback. |
| `MAX_SIDE` | `0` | Si `>0`, redimensiona el lado mayor a ese valor antes de recortar. |
| `SEED` | — | Si se define, fija la semilla (máscara + init reproducibles). Sin definir = comportamiento histórico de `restorationGRIS.py`. |
| `MASK_PATH` | — | `.npy` (bool `H×W`) con máscara fija de pixeles observados. Si se define, ignora `MASK_FRAC` y no usa Bernoulli; se le aplica el mismo `ReflectionPad2d(1)` que a la imagen. Ver `dip.frontier_mask`. |

### Salidas en `OUTPUT_DIR`

`mask.png` · `final_comparison.png` (pixel-exacto) ·
`comparison_annotated.png` (con colorbar + PSNR/SSIM) · `psnr_curve.png` ·
`snapshots_contact.png` (grilla con toda la trayectoria en una sola imagen) ·
`metrics.csv` (últimas filas: `final`, `mae`, `fallbacks`) ·
`restored.png` / `restored.npy` · `original.npy` ·
`snapshots/iter_XXXXX.png` (cada `SNAPSHOT_EVERY`, en su propia subcarpeta).

## Barrido de máscaras (cluster)

`dip/cluster/dip_sweep.slurm` corre `dip.restoration` para
`MASK_FRAC ∈ {0.50, 0.70, 0.80, 0.90, 0.95, 0.98, 0.99}`:

```bash
sbatch dip/cluster/dip_sweep.slurm                       # 128×128 (default)
RES=64 sbatch --export=ALL dip/cluster/dip_sweep.slurm   # 64×64
```

Genera primero la imagen de entrada con `simulacion/continuo/phase_diagram.slurm`
(o `./venv/bin/python simulacion/continuo/phase_diagram.py` en local).

## Experimento de frontera (cluster)

1. Local: `./venv/bin/python -m dip.frontier_mask` → escribe
   `dip/data/restoration/masks/mf<frac>/mask_<name>.npy` (+ `preview.png` por `mf`).
   Perillas: `OBS_FRACS` (default `0.02 0.01 0.005 0.003 0.002 0.001`),
   `EDGE_GAMMA`, `MIX_FRAC`, `SMOOTH_SIGMA`.
2. Commit + push (las máscaras están versionadas bajo `dip/data/`).
3. Cluster: `sbatch dip/cluster/dip_frontier.slurm` corre
   `MFS {0.980 … 0.999} × MASKS {uniform, frontier, frontier_mix, spread}`
   (24 corridas) → `results/dip_frontier/mf<frac>/<name>/`.
   Subconjunto: `MFS="0.990 0.999" MASKS="frontier spread" sbatch --export=ALL dip/cluster/dip_frontier.slurm`.
