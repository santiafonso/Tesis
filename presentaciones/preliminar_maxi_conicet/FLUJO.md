# Cómo se corrió todo

## 1. El KMC
- Partí del código del grupo y le arreglé dos errores: el refresco de la superficie al cambiar el potencial y el `− J1` en el
  salto de difusión. Le agregué checkpoint para poder cortar y retomar.
- Lo compilé en Serafín. Cada corrida es un punto (log Ξ, log ℓ, g) y da el SoC máximo.

## 2. El crudo (g = −4, todos los puntos)
- Armé una grilla de 64×64 puntos y la partí en 4 tandas, una por nodo (`kmc_grid.py tandas`).
- Cada tanda corrió en Serafín, a 1 núcleo por corrida (`kmc_tanda.slurm`). Las más lentas (log ℓ < −2.5) corrieron con
  checkpoint, pasando de job en job hasta terminar (`kmc_largo.sh` + `kmc_largo_relevo.sh`).
- Junté los resultados (`kmc_results.py`) y armé el mapa (`kmc_grid.py mapa`).

## 3. La reconstrucción con 96 puntos (los 13 g)
Para cada g corre un loop automático (`kmc_auto.py`) que repite:
1. **Elegir puntos** (`kmc_planner.py next`): primero una grilla gruesa de 30 puntos, después puntos sobre el acantilado
   (bisección) y por último puntos donde más se equivoca la reconstrucción (relleno).
2. **Simularlos** en Serafín (`kmc_tanda.slurm`, con un tope de 8 h por corrida).
3. **Cargar los resultados** (`kmc_results.py` → `kmc_planner.py add`). Si una corrida no terminó, queda como pseudo.
4. Volver a 1 hasta tener los 96 puntos.

Con los 96 puntos:
- **TPS**: interpola los puntos respetando el acantilado y la monotonía (`interp.py`).
- **DIP**: corre en Mendieta (GPU) (`kmc_dip.py prepare` → `kmc_dip.slurm`).
- **Fusión**: TPS cerca del acantilado y DIP en la zona suave (`kmc_dip.py fuse`). Ese es el mapa final.

## 4. El control (para medir el error)
- Sorteé 32 puntos que no se usaron para reconstruir: 3/4 en las zonas difíciles (el frente y donde el KMC se aparta del
  continuo) y 1/4 al azar (`kmc_control.py pick`).
- Los simulé y comparé contra el mapa final, lo que da el RMS (`kmc_control.py eval`).

## 5. El chequeo de los pseudo
- Los pseudo (las corridas cortadas a las 8 h) los volví a correr con checkpoint hasta el final. Los que terminaron bien
  reemplazaron al pseudo y rehice la reconstrucción.

## 6. Comparaciones
- Crudo vs reconstrucción en g = −4 (¿la reconstrucción es fiel?).
- KMC vs continuo en los 13 g, y cuánto se corre la frontera con g.
