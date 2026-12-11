#!/bin/bash
#SBATCH --job-name=kmc_tanda
#SBATCH --partition=multi
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --time=08:00:00
#SBATCH --output=logs/tanda_%j.out
#SBATCH --error=logs/tanda_%j.err
# Una tanda del planificador (reconstruccion/kmc_planner.py next -> tanda_XX.csv) en un nodo de Serafin.
# 1 nucleo por corrida, NREP replicas por punto para llenar el nodo, y un archivo de estado por
# corrida con el codigo de salida (reconstruccion/kmc_results.py lo lee):
#
#   runs/r<row>_c<col>_k<rep>/datos-*.dat   salida del KMC
#   runs/r<row>_c<col>_k<rep>/estado.txt    "rc=corriendo inicio=<epoch>" mientras corre;
#                                           "rc=<n> segundos=<s>" al terminar
#                                           (0 = terminado, 124 = cortado por tope, otro = error)
#
# Uso (desde la carpeta de la tanda, que tiene tanda.csv y logs/):
#   sbatch ~/kmc/kmc_tanda.slurm [tanda.csv]                        Serafin: nodo entero (64 nucleos)
#   sbatch -p short --time=00:59:00 -c 10 ~/kmc/kmc_tanda.slurm      Mulatona: pocos nucleos (puntos rapidos)
# tanda.csv: row,col,logxi,logell,xi,ell[,g]. Con la columna g (opcional) cada punto corre con su g
# (4to argumento del KMC) en runs/g<g>_r..._c..._k.../: varios g en un mismo nodo. Sin g: -4.
# Env: KMC_DIR (default ~/kmc: kmc_fast + CS-40x20x40.xyz), NREP (default: nucleos / puntos),
#      MARGIN (segundos antes del fin del job en que se corta cada corrida, default 600),
#      TOPE_MAX (segundos maximos por corrida, p. ej. al correr como step dentro de un job largo),
#      KEEP_VMD=1 para grabar y guardar los vmd-*.xyz (80-180 MB por corrida; sin eso el KMC no los graba),
#      SCRATCH (default /scratch/$USER), SYNC (segundos entre copias al home, default 600).
# Cada corrida trabaja en el disco local del nodo ($SCRATCH) y al home van solo datos-*.dat,
# parametros.dat y kmc.out, cada SYNC s y al final (pedido del CCAD: no castigar el BeeGFS de los homes).
# Sin $SCRATCH escribible corre en runs/ como antes.
# Reenviar la misma tanda saltea las corridas con rc=0 (retoma cortadas y errores).
set -u
TANDA=${1:-tanda.csv}
KMC_DIR=${KMC_DIR:-$HOME/kmc}
MARGIN=${MARGIN:-600}
NCORES=${SLURM_CPUS_PER_TASK:-$(nproc)}
EXE="$KMC_DIR/kmc_fast"
XYZ="$KMC_DIR/CS-40x20x40.xyz"
[[ -x $EXE && -f $XYZ && -f $TANDA ]] || { echo "falta $EXE, $XYZ o $TANDA"; exit 1; }

# 1 hilo por corrida y sin pinning de OpenMP (con OMP_PROC_BIND todas irian al mismo nucleo)
export OMP_NUM_THREADS=1 OMP_PROC_BIND=false
unset OMP_PLACES

# Fin del job: tiempo restante segun SLURM ([D-]HH:MM:SS, MM:SS)
left=$(squeue -h -j "${SLURM_JOB_ID:-0}" -o %L 2>/dev/null)
to_secs() {
  local s=$1 d=0
  [[ $s == *-* ]] && { d=${s%%-*}; s=${s#*-}; }
  IFS=: read -ra p <<< "$s"
  local t=0; for x in "${p[@]}"; do t=$((t * 60 + 10#$x)); done
  echo $((d * 86400 + t))
}
if [[ -n $left && $left != INVALID && $left != UNLIMITED ]]; then END=$(( $(date +%s) + $(to_secs "$left") ))
else END=$(( $(date +%s) + 2 * 86400 )); fi

mapfile -t PTS < <(tail -n +2 "$TANDA" | grep -v '^\s*$')
NPTS=${#PTS[@]}
NREP=${NREP:-$(( NCORES / NPTS > 0 ? NCORES / NPTS : 1 ))}
echo "$(date): $NPTS puntos x $NREP replicas en $NCORES nucleos; fin del job $(date -d @$END)"

# Disco local del nodo para las corridas (ver arriba); se borra al salir
SCR=${SCRATCH:-/scratch/$USER}/kmc_${SLURM_JOB_ID:-0}_${SLURM_STEP_ID:-0}_$$
SYNC=${SYNC:-600}
mkdir -p "$SCR" 2>/dev/null || SCR=
trap '[[ -n $SCR ]] && rm -rf "$SCR"' EXIT
export KMC_VMD=${KEEP_VMD:-0}

# volcar <de> <a>: copia los archivos chicos de una corrida. El ckpt va primero: al retomar, el KMC
# recorta datos al bin del ckpt, asi que datos nunca puede quedar mas viejo que el ckpt. Via .tmp + mv:
# en el home nunca hay un archivo a medias.
volcar() {
  local f
  for f in "$1"/ckpt-*.bin "$1"/datos-*.dat "$1"/parametros.dat "$1"/kmc.out; do
    [[ -f $f ]] || continue
    cp "$f" "$2/.${f##*/}.tmp" && mv -f "$2/.${f##*/}.tmp" "$2/${f##*/}"
  done
}

# correr_y_volcar <pid> <w> <dd>: espera al KMC (pid) que corre en w volcando a dd cada SYNC s
# (multiplo de 5); al final vuelca, borra w y devuelve el codigo del KMC. Con w = dd solo espera.
correr_y_volcar() {
  local pid=$1 w=$2 dd=$3 n=0 rc
  if [[ $w == "$dd" ]]; then wait "$pid"; return; fi
  while kill -0 "$pid" 2>/dev/null; do
    sleep 5; n=$((n + 5))
    (( n % SYNC == 0 )) && volcar "$w" "$dd"
  done
  wait "$pid"; rc=$?
  volcar "$w" "$dd"
  compgen -G "$w/ckpt-*.bin" > /dev/null || rm -f "$dd"/ckpt-*.bin  # termino: el KMC borro su ckpt
  [[ ${KEEP_VMD:-0} == 1 ]] && cp "$w"/vmd-*.xyz "$dd"/ 2>/dev/null
  cd "$dd" && rm -rf "$w"
  return $rc
}

mkdir -p runs
launched=0
for rep in $(seq 1 "$NREP"); do
  for line in "${PTS[@]}"; do
    IFS=, read -r row col logxi logell _ _ g <<< "$line"
    g=${g//[[:space:]]/}
    d=$(printf "runs/%sr%03d_c%03d_k%d" "${g:+g${g}_}" "$row" "$col" "$rep")
    grep -q '^rc=0 ' "$d/estado.txt" 2>/dev/null && continue
    while (( $(jobs -rp | wc -l) >= NCORES )); do wait -n; done
    tope=$(( END - $(date +%s) - MARGIN ))
    [[ -n ${TOPE_MAX:-} ]] && (( tope > TOPE_MAX )) && tope=$TOPE_MAX
    (( tope > 60 )) || { echo "$(date): sin tiempo, no lanzo mas"; break 2; }
    mkdir -p "$d"; rm -f "$d"/datos-*.dat "$d"/vmd-*.xyz "$d"/parametros.dat
    ln -sf "$XYZ" "$d/CS-40x20x40.xyz"
    (
      dd=$PWD/$d; w=$dd
      if [[ -n $SCR ]]; then
        w=$SCR/${d#runs/}
        { mkdir -p "$w" && ln -sf "$XYZ" "$w/CS-40x20x40.xyz"; } || w=$dd
      fi
      cd "$w" || exit
      t0=$(date +%s)
      echo "rc=corriendo inicio=$t0" > "$dd/estado.txt"
      timeout "$tope" "$EXE" "$logxi" "$logell" "$rep" ${g:+"$g"} > kmc.out 2>&1 &
      correr_y_volcar $! "$w" "$dd"; rc=$?
      echo "rc=$rc segundos=$(( $(date +%s) - t0 )) xi=$logxi el=$logell g=${g:--4}" > "$dd/estado.txt"
      [[ ${KEEP_VMD:-0} == 1 ]] || rm -f "$dd"/vmd-*.xyz
    ) &
    launched=$((launched + 1))
    echo "$(date): [$launched] ${g:+g$g }r$row c$col k$rep  log xi $logxi  log l $logell  (tope ${tope}s)"
    sleep 1.1  # el KMC siembra con srand(time(0)): un arranque por segundo -> semillas distintas
  done
done
wait
echo "$(date): fin. estados:"; cat runs/*/estado.txt | cut -d' ' -f1 | sort | uniq -c
