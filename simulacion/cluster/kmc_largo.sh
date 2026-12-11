#!/bin/bash
# Corridas KMC largas, sin tope total: el KMC con checkpoint (kmc_ckpt, KMC_CKPT=1) corre hasta el fin
# del job que lo contiene (menos MARGIN), guarda el estado al recibir SIGTERM y la proxima vez que se
# lance esta misma tanda retoma cada corrida donde quedo (misma trayectoria bit a bit que sin cortar).
# Pensado para correr como step dentro de un contenedor (simulacion/cluster/kmc_largo_relevo.sh lo relanza en el
# siguiente cuando vence el actual):
#   srun --jobid=<cont> --overlap -N1 -n1 -c<n> bash ~/kmc/kmc_largo.sh tanda.csv
#
# tanda.csv: row,col,logxi,logell,xi,ell,g (como kmc_tanda.slurm). runs/g<g>_r<row>_c<col>_k<rep>/:
#   datos-*.dat, ckpt-*.bin (mientras no termina) y estado.txt:
#     rc=corriendo inicio=<epoch> tramo=<n>
#     rc=0   segundos=<total>  -> terminado (kmc_results: SoC final)
#     rc=124 segundos=<total>  -> pausado con checkpoint (kmc_results: cota); relanzar retoma
# Env: KMC_DIR (default ~/kmc: kmc_ckpt + CS-40x20x40.xyz), NREP (default 2), MARGIN (default 900 s),
#      SCRATCH (default /scratch/$USER), SYNC (segundos entre copias al home, default 600), KEEP_VMD=1.
# Cada corrida trabaja en el disco local del nodo ($SCRATCH): trae del home datos/ckpt/kmc.out, y al home
# vuelven ckpt-*.bin, datos-*.dat, parametros.dat y kmc.out cada SYNC s y al final (pedido del CCAD: no
# castigar el BeeGFS de los homes). Sin $SCRATCH escribible corre en runs/ como antes.
set -u
TANDA=${1:-tanda.csv}
KMC_DIR=${KMC_DIR:-$HOME/kmc}
MARGIN=${MARGIN:-900}
NREP=${NREP:-2}
EXE="$KMC_DIR/kmc_ckpt"
XYZ="$KMC_DIR/CS-40x20x40.xyz"
[[ -x $EXE && -f $XYZ && -f $TANDA ]] || { echo "falta $EXE, $XYZ o $TANDA"; exit 1; }
export OMP_NUM_THREADS=1 OMP_PROC_BIND=false KMC_CKPT=1
unset OMP_PLACES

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
echo "$(date): ${#PTS[@]} puntos x $NREP replicas; fin del job $(date -d @$END)"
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
for rep in $(seq 1 "$NREP"); do
  for line in "${PTS[@]}"; do
    IFS=, read -r row col logxi logell _ _ g <<< "$line"
    g=${g//[[:space:]]/}; g=${g:--4}
    d=$(printf "runs/g%s_r%03d_c%03d_k%d" "$g" "$row" "$col" "$rep")
    grep -q '^rc=0 ' "$d/estado.txt" 2>/dev/null && continue
    tope=$(( END - $(date +%s) - MARGIN ))
    (( tope > 300 )) || { echo "$(date): sin tiempo, no lanzo mas"; break 2; }
    mkdir -p "$d"
    ln -sf "$XYZ" "$d/CS-40x20x40.xyz"
    (
      dd=$PWD/$d
      cd "$dd" || exit
      prev=0; tramo=1
      if ls ckpt-*.bin > /dev/null 2>&1; then
        prev=$(sed -n 's/.*segundos=\([0-9]*\).*/\1/p' estado.txt 2>/dev/null); prev=${prev:-0}
        t=$(sed -n 's/.*tramo=\([0-9]*\).*/\1/p' estado.txt 2>/dev/null); tramo=$(( ${t:-0} + 1 ))
      else
        rm -f datos-*.dat vmd-*.xyz parametros.dat  # arranque de cero (o el tramo anterior no llego a guardar)
      fi
      w=$dd
      if [[ -n $SCR ]]; then
        w=$SCR/${d#runs/}
        ok=0; mkdir -p "$w" && ln -sf "$XYZ" "$w/CS-40x20x40.xyz" && ok=1
        for f in ckpt-*.bin datos-*.dat parametros.dat kmc.out; do [[ ! -f $f ]] || cp "$f" "$w/" || ok=0; done
        (( ok )) || w=$dd
      fi
      cd "$w" || exit
      t0=$(date +%s)
      echo "rc=corriendo inicio=$t0 segundos=$prev tramo=$tramo" > "$dd/estado.txt"
      timeout "$tope" "$EXE" "$logxi" "$logell" "$rep" "$g" >> kmc.out 2>&1 &
      correr_y_volcar $! "$w" "$dd"; rc=$?
      echo "rc=$rc segundos=$(( prev + $(date +%s) - t0 )) tramo=$tramo xi=$logxi el=$logell g=$g" > "$dd/estado.txt"
      [[ ${KEEP_VMD:-0} == 1 ]] || rm -f "$dd"/vmd-*.xyz
    ) &
    echo "$(date): g$g r$row c$col k$rep  log xi $logxi  log l $logell  (tope ${tope}s)"
    sleep 1.1  # srand(time(0)) en el arranque de cero: un segundo entre corridas -> semillas distintas
  done
done
wait
echo "$(date): fin del tramo. estados:"; cat runs/*/estado.txt | cut -d' ' -f1 | sort | uniq -c
