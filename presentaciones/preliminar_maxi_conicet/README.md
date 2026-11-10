# Para Maxi — estado al 4/11/2026 (00:20)

Deck de la reunión: https://claude.ai/artifact/ErD4jMLrqCKqs7pchqFuW3 (`presentaciones/presentacion9_04_11/`).
Todo con el **KMC corregido** (refresco de superficie + `− J1`) y recortado a **log ℓ ≥ −3** (lo que pidió Maxi el 2/11).

## Estado de las simulaciones

| Qué | Listo | Falta | Nota |
|---|---|---|---|
| Reconstrucciones de los 13 g (g = −8 … +4) | **13/13 terminadas** | — | 96 puntos por g = 1248 en total: **945 simulados + 303 pseudo** |
| Crudo denso 64×64 de g = −4, log ℓ ≥ −2.5 | **3072/3072** | — | terminado 21/10 |
| Crudo denso 64×64 de g = −4, log ℓ −3 … −2.5 | **306/384** | **78** | con checkpoint (p1 79, p2 84, p3 74, p4 69 de 96) |
| Crudo g = −4 en total (log ℓ ≥ −3) | **3378/3456 (98 %)** | 78 | los 78 son las columnas más lentas (−3.05 ~22 h por corrida) |
| Pseudo corridos hasta el final (chequeo) | **170/185** | **15** | tandas 01, 02 y 04c completas; 03 58/62, 04a 25/33, 04b 13/16 |
| Pseudo sin tanda todavía | — | 105 | son de la meseta (valor ≥ 0.8): casi no pueden cambiar |
| Tamaño de red (Fig. 10 del paper) | prueba 60×20×60 | 3 × 64 corridas | SoC 0.424 (paper ≈ 0.41); falta largarlo |

**Ahora no corre nada.** Los contenedores 437633/34 vencieron el 3/11 a las ~02:00. Los nuevos (438392/93) están en cola,
y **Serafín está en mantenimiento (`beegfs maint`), con los 64 nodos en draining/drained**. Los relevos están vivos en el login
de Mendieta y retoman solos desde el checkpoint cuando vuelva el cluster.
Estimado una vez que arranque: ~1 día para los 78 del crudo y los 15 pseudo.

De los 170 pseudo terminados, 105 pasaron a medidos. Los otros 65 **terminaron por NaN sin tocar el corte** (error 2): su SoC
es una cota y siguen como pseudo con max(pseudo, SoC). Ya están cargados en los mapas (`diapo_*`). El control mejoró en casi
todos los g (g−4 0.041 → 0.035, g0 0.021 → 0.016).

## Números clave

- **Control (puntos que no se usaron para reconstruir)**: RMS entre 0.009 (g = +1, 40.7 dB) y 0.051 (g = −1, 25.8 dB).
  Detalle por g: `diapo_resumen.csv`.
- **g = −4, crudo denso vs reconstrucción con 96 puntos**: RMS **0.031** (`g-4_continuo_vs_kmc.png`, fila 2).
- **Continuo, crudo vs reconstrucción con 96 puntos**: RMS **0.003**, 49.7 dB, error máximo 0.04. *Ojo*: no es la misma figura
  repetida. El continuo no tiene ruido, son dos mesetas con un escalón, y la bisección pone los puntos sobre el escalón.
- **KMC − continuo, g = −4**: RMS 0.18 (crudo vs crudo) ≈ 0.18 (reconstruido vs reconstruido). **Con 96 puntos se ve la misma
  diferencia física que con 3378.**
- **Corrimiento de la frontera vs g** (`diapo_corrimiento.png`): el acantilado se corre Δ log Ξ ≈ **0.106·g**
  (−0.85 en g = −8, +0.38 en g = +4). La caída en ℓ se adelanta −1.46 en g = −8, −0.46 en g = −4 y ~0 en g ≥ 0.
  **No satura** hasta g = −8.

## Qué figura mostrar según lo que pregunten

| Si preguntan… | Figura |
|---|---|
| "¿Cómo quedaron los g?" | `diapo_mapas.png` (13 mapas finales con medidos / pseudo / control) o `13g_reconstruidos.png` |
| "¿En qué se diferencia del continuo?" | `diapo_diferencias.png` (13 mapas KMC − continuo) |
| "¿Cómo se mueve la frontera con g?" | `diapo_corrimiento.png` + columnas de `diapo_resumen.csv` |
| "¿La reconstrucción es fiel?" (crudos + reconstruido) | `g-4_continuo_vs_kmc.png` (3×3) o los paneles sueltos en `g-4_paneles/` |
| "¿Los pseudo están bien?" | `pseudo_antes_despues.png` / `.csv` (el pozo de g−1 cambia hasta 0.69) |

## Código (`codigo/`, copias del repo al 4/11; los originales están en el branch `autoexp`)

Flujo: **KMC (C++) → tandas en Serafín → resultados → reconstrucción TPS + DIP → control**.

| Carpeta | Archivo | Qué hace | Original |
|---|---|---|---|
| `1_kmc/` | `kmc_ckpt_refresco_ef.cpp` (+ `acumulador_claude.h`) | El KMC en uso: refresco de superficie + `− J1` + checkpoint. Compilar: `g++ -O3 -fopenmp kmc_ckpt_refresco_ef.cpp -o kmc_ckpt` | `autoexp/kmc/investigacion_soc0/` |
| `2_crudo/` | `kmc_grid.py` | **Crudo denso**: `tandas` arma la grilla 64×64 en N partes (`parte_k.csv`: row, col, log Ξ, log ℓ, Ξ, ℓ, g), y `mapa` arma el mapa 64×64 desde los resultados | `autoexp/` |
| | `parte_1.csv`, `parte_1_ckpt.csv` | Ejemplo de tanda del crudo (log ℓ ≥ −2.5 sin checkpoint / log ℓ < −2.5 con checkpoint) | `autoexp/kmc/g-4/grid64_refresco/` |
| | `kmc_results.py` | Lee las carpetas de las corridas (`estado.txt` con rc, `datos-*.dat`) y da el SoC final por punto (mediana de réplicas, cota si no terminó, descarta filas basura) | `autoexp/` |
| `3_reconstruccion/` | `kmc_planner.py` | **Elige los 96 puntos** (grilla 6×5 → bisección del acantilado → relleno por validación cruzada) y hace la **reconstrucción TPS** (`reconstruct`) | `autoexp/` |
| | `interp.py` | La TPS en sí: por lados del acantilado + rampa + monotonía/cotas + respetar los puntos medidos | `autoexp/` |
| | `kmc_dip.py` | **TPS + DIP**: `prepare` arma la entrada del DIP; `fuse` junta TPS (cerca del acantilado) y DIP (zona suave), mejor de 2 semillas, con guarda → `dip/final.npy` | `autoexp/` |
| | `restoration.py` | El DIP (red `skip`, MSE solo en los puntos observados) | `dip/` |
| | `kmc_control.py` | `pick` sortea los 32 puntos de control (75 % críticos, 25 % uniformes); `eval` calcula el RMS | `autoexp/` |
| `4_cluster/` | `kmc_tanda.slurm` | **El job que corre una tanda** en un nodo de Serafín (1 núcleo por corrida, réplicas para llenar el nodo, tope 8 h) | `slurm/kmc/` |
| | `contenedor.slurm` | Reserva un nodo entero 48 h (`sleep`); las tandas corren adentro como steps (la cola se paga una vez) | `slurm/kmc/` |
| | `kmc_largo.sh` + `kmc_largo_relevo.sh` | Corridas largas con checkpoint (crudo log ℓ < −2.5, pseudo). El relevo, en el login de Mendieta, las pasa de contenedor en contenedor | `slurm/kmc/`, `scripts/` |
| | `kmc_auto.py` + `kmc_auto_all.sh` | **El loop que manda todo**: uno por g. Pide la tanda al planificador, la manda a Serafín, espera, carga los resultados y repite hasta los 96 puntos; después DIP y control | `autoexp/`, `scripts/` |
| | `kmc_dip.slurm` | El job del DIP en Mendieta (GPU) | `slurm/` |

## Preguntas abiertas para ellos

1. **Fin por NaN (error 2)**: cuando la corrida pasa el tiempo nominal sin tocar el corte, escribe fuera del arreglo y sale por
   NaN. Ya está escrita la versión con tope (`NbinsMax = 4 × Nbins`, `kmc_ckpt_ef_tope.cpp`), pero **no está desplegada**.
   ¿La usamos para lo que falta?
2. **Superficie 100 % llena → `potencial()` sin raíz** (con g < 0 y Ξ alto): parece un corte, pero sale por NaN.
3. **Segundos vecinos con g ≠ 0**: sus tasas no se actualizan. Impacto medido chico (−0.01 SoC).
4. **Tamaño de red**: ¿largamos la Fig. 10 (3 × 64 corridas, ~1 nodo durante 3–4 h)? La Tabla 3, filas 4–6, tiene (Ξ, ℓ)
   invertidos.
