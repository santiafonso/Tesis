#!/bin/bash
#SBATCH --job-name=kmc_hilos
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --time=00:40:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
# Mini estudio de hilos del KMC "afectados" (pedido de Maxi, 16/12/2026) en un nodo rome (64 nucleos).
#  B: N corridas a la vez de 1 hilo (N = 1..64) -> cuanto se frena cada corrida al compartir el nodo
#     (cache/memoria); es como corre la tanda de verdad (kmc_largo.sh: 64 corridas de 1 hilo por nodo).
#  C: hibridos con el nodo lleno (32 corridas x 2 hilos, 16 x 4).
#  A: 1 corrida con T hilos (T = 1..64) -> si una corrida sola acelera (en la laptop: no).
# Todas con el mismo punto y KMC_SEED=1: mismo trabajo y misma salida (md5 de datos-*.dat en el csv).
# Orden: repeticion por fuera (B, C, A dentro), asi si se acaba el tiempo queda al menos una vuelta entera;
# no lanza rondas nuevas pasados BUDGET s. Las corridas van en /scratch del nodo y se borran al medir;
# al home vuelve solo resultados_<job>.csv (unos KB). Sin checkpoint ni vmd.
#   mkdir -p ~/kmc/hilos/logs && cd ~/kmc/hilos && (sbatch) kmc_hilos.slurm
# Ojo: la cuenta tiene tope de 4 jobs a la vez (AssocMaxJobsLimit); con la tanda en 4 nodos queda en cola.
# csv: estudio,T,N,rep,corrida,wall,user,sys,md5,ronda_wall  (T = hilos por corrida, N = corridas a la vez)
set -u
EXE=${EXE:-$HOME/kmc/afectados/kmc_ckpt}
XYZ=${XYZ:-$HOME/kmc/afectados/CS-40x20x40.xyz}
XI=${XI:-0} EL=${EL:-0.5} G=${G:--4} REPS=${REPS:-3} BUDGET=${BUDGET:-1800}
NS=${NS:-"1 2 4 8 16 32 64"} TS=${TS:-"1 2 4 8 16 32 64"} HIB=${HIB:-"32x2 16x4"}
JOB=${SLURM_JOB_ID:-local}
OUT=${OUT:-${SLURM_SUBMIT_DIR:-$PWD}/resultados_${JOB}.csv}
W=${SCRATCH:-/scratch/$USER}/hilos_$JOB
mkdir -p "$W" 2>/dev/null || W=$(mktemp -d)
[[ -x $EXE && -f $XYZ ]] || { echo "falta $EXE o $XYZ"; exit 1; }
unset OMP_PLACES KMC_CKPT KMC_VMD
T0=$(date +%s)
echo "$(date): job $JOB en $(hostname), $(nproc) nucleos, $(lscpu | sed -n 's/^Model name: *//p'), trabajo en $W"
echo "punto log xi $XI, log l $EL, g $G; reps $REPS; B: N = $NS; C: $HIB; A: T = $TS"
echo "estudio,T,N,rep,corrida,wall,user,sys,md5,ronda_wall" > "$OUT"

una() {  # una <dir> <hilos>: el punto en <dir> con <hilos> hilos; tiempos (real user sys) en time.txt
  mkdir -p "$1" && cd "$1" && ln -sf "$XYZ" . || return 1
  local TIMEFORMAT="%R %U %S"
  { time env OMP_NUM_THREADS="$2" OMP_PROC_BIND=false KMC_SEED=1 "$EXE" "$XI" "$EL" 1 "$G" > kmc.out 2>&1 ; } 2> time.txt
}

ronda() {  # ronda <estudio> <N> <T> <rep>: N corridas a la vez de T hilos cada una
  local d=$W/${1}_N${2}_T${3}_r${4} i t0 t1 rw wall user sys md5
  if (( $(date +%s) - T0 > BUDGET )); then echo "$(date): sin tiempo, salteo $1 N=$2 T=$3 rep $4"; return; fi
  t0=$(date +%s.%N)
  for i in $(seq 1 "$2"); do ( una "$d/c$i" "$3" ) & done
  wait
  t1=$(date +%s.%N)
  rw=$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.2f", b - a}')
  for i in $(seq 1 "$2"); do
    read -r wall user sys < "$d/c$i/time.txt" 2>/dev/null || { wall=NA; user=NA; sys=NA; }
    md5=$(cat "$d/c$i"/datos-*.dat 2>/dev/null | md5sum | cut -c1-8)
    echo "$1,$3,$2,$4,$i,$wall,$user,$sys,$md5,$rw" >> "$OUT"
  done
  echo "$(date): $1 N=$2 T=$3 rep $4: ronda ${rw} s, ultima: $(tail -1 "$d/c$2/kmc.out" 2>/dev/null)"
  rm -rf "$d"
}

for rep in $(seq 1 "$REPS"); do
  for n in $NS; do ronda B "$n" 1 "$rep"; done
  for h in $HIB; do ronda C "${h%x*}" "${h#*x}" "$rep"; done
  for t in $TS; do ronda A 1 "$t" "$rep"; done
done
rm -rf "$W"
echo "$(date): fin ($(( $(date +%s) - T0 )) s)"
