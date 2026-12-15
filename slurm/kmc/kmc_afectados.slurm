#!/bin/bash
#SBATCH --job-name=kmc_af
#SBATCH --partition=multi
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --time=2-00:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
# Re-simulacion de los 13 g con KMC-Galvanostatic-afectados.cpp (Maxi, 14/12/2026: 2da capa de tasas).
# Un nodo entero; corre kmc_largo.sh (checkpoint, /scratch del nodo, volcado al home cada SYNC s) en cada
# carpeta de tanda que se le pase, en paralelo, repartiendo los nucleos (MAXJOBS = nucleos / carpetas).
# Al vencer, cada corrida guarda su checkpoint; reenviar el mismo comando (o encadenarlo con
# --dependency=afterany:<id>) retoma donde quedo y saltea las terminadas (rc=0).
#
#   cd ~/kmc/tandas/afectados
#   (sbatch) -J af_p1 ~/kmc/afectados/kmc_afectados.slurm p1            # turno 1: una parte por nodo
#   (sbatch) -J af_t2a --dependency=afterany:<p1>:<p2> ~/kmc/afectados/kmc_afectados.slurm p1 p2   # turno 2
#
# Cada carpeta: tanda.csv (row,col,logxi,logell,xi,ell,g,nrep,...) y logs/.
set -u
export KMC_DIR=${KMC_DIR:-$HOME/kmc/afectados} SYNC=${SYNC:-1800} NREP=${NREP:-2}
export MAXJOBS=$(( ${SLURM_CPUS_PER_TASK:-64} / $# ))
echo "$(date): job ${SLURM_JOB_ID:-?} en $(hostname), carpetas: $*, MAXJOBS=$MAXJOBS por carpeta, KMC_DIR=$KMC_DIR"
for d in "$@"; do
  ( cd "$d" && bash "$KMC_DIR/kmc_largo.sh" tanda.csv > "logs/largo_${SLURM_JOB_ID:-0}.log" 2>&1 ) &
done
wait
echo "$(date): fin"
