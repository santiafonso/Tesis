# Tesis: diagramas de fase de intercalación con pocas simulaciones KMC

Tesis de grado en Ciencias de la Computación (FaMAF, Universidad Nacional de Córdoba). En curso.

Cada punto del diagrama de fases SoC_max(log Ξ, log ℓ) es una simulación de Monte Carlo cinético
(KMC), y cada una es cara: las más lentas tardan horas. Por eso se simula solo una muestra
chica de puntos, elegidos de a tandas (96 por valor de `g`), y el resto del mapa (128×128) se
reconstruye con interpolación (TPS) y Deep Image Prior (DIP).

## Las tres partes

| Carpeta | Qué es | Lenguaje | Para empezar |
|---|---|---|---|
| [`simulacion/`](simulacion/) | **El KMC galvanostático** (versión corregida, con checkpoint y tope), los scripts del cluster y el modelo continuo (`galpynostatic`) para comparar | C++ / OpenMP | [`simulacion/README.md`](simulacion/README.md) |
| [`reconstruccion/`](reconstruccion/) | **De pocos puntos al mapa entero**: elegir qué puntos simular, leer los resultados del KMC, reconstruir (TPS + fusión con DIP) y medir el error con puntos de control | Python | [`reconstruccion/README.md`](reconstruccion/README.md) |
| [`dip/`](dip/) | **Deep Image Prior**: la red que completa la imagen a partir de los píxeles conocidos, con el código original de DIP adentro | Python / PyTorch | [`dip/README.md`](dip/README.md) |

`presentaciones/` son las filminas de las reuniones (no es código).

## Cómo encajan

```
 simulacion/                      reconstruccion/                          dip/
 ───────────                      ───────────────                          ────
                     tanda.csv
 KMC por punto  ◄──────────────  kmc_planner next
 (log Ξ, log ℓ, g)                (grilla → bisección del acantilado → relleno)
        │
        │ datos-*.dat
        ▼
 SoC al corte   ──────────────►  kmc_results → kmc_planner add  ...hasta 96 puntos
                                        │
                                        ├── TPS (interp.py) ─────────────┐
                                        └── kmc_dip prepare ──────────►  restoration (red skip)
                                                                         │
                                 kmc_dip fuse  ◄─────────────────────────┘
                                 (TPS cerca del acantilado, DIP en la zona suave)
                                        │
                                        ▼
                                 mapa final 128×128 → kmc_control (puntos no usados) → error RMS
```

## Instalación

```bash
pip install -r requirements.txt                          # partes en Python
g++ -O3 -fopenmp simulacion/KMC-Galvanostatic.cpp -o kmc  # el KMC
```

El código de Python se corre como módulo desde la raíz del repo, por ejemplo
`python -m reconstruccion.kmc_planner ...` o `python -m dip.restoration`.

## Branches

| Branch | Qué tiene |
|---|---|
| `master` | Este código ordenado, en las tres partes. |
| `autoexp` | La bitácora completa: el estado de los loops de cada `g`, los resultados del KMC, las figuras, los scripts de cada análisis y el borrador de la tesis. Ahí está todo lo que se corrió, con sus rutas originales (`autoexp/...`). |
| `physics-calibration`, `curvefit-frontier` | Alternativas que se probaron y quedaron de lado: calibrar `g` con pocos puntos y una reconstrucción geométrica de la frontera. |

## Créditos

`dip/models/`, `dip/utils/` y `dip/notebooks/` vienen de
[Deep Image Prior](https://github.com/DmitryUlyanov/deep-image-prior), de Dmitry Ulyanov,
Andrea Vedaldi y Victor Lempitsky (CVPR 2018), con licencia Apache 2.0 (ver `LICENSE` y `NOTICE`).
El KMC parte del código del grupo (Gavilán-Arriazu et al., *Entropy* 2025, 27, 663).
