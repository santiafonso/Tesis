///-------------------------------------------------------------------------------------///
///--- KMC galvanostatico — sin clusters, xi y el parametrizables via argv -------------///
///  Uso: ./ejecutable <xi> <el> <numValue> [g=-4]                                      ///
///  Optimizaciones:                                                                    ///
///  - acumulador.h: Fenwick tree O(log N) en vez de scan O(N) por paso                ///
///  - Preparar() solo al inicio; VelocidadesAds/Dif usan updates incrementales        ///
///  - potencial() lazy: solo se recalcula cuando cambia la superficie                  ///
///  - has_surface_neighbor[] precomputado para decidir si recalcular potencial         ///
///  - Sin clusters(): elimina BFS O(N) y acumuladores PNN2/NN2 por paso               ///
///  - Actualizacion de eventos por "sitios afectados" (AgregarAfectados, reglas A-E,   ///
///    con vecinos inversos numvec_inv/numven_inv): tras cada cambio de ocupacion se    ///
///    recalculan TODOS los sitios cuyos eventos dependen del sitio que cambio,         ///
///    incluida la 2a capa (antes solo la 1a -> tasas de salto viejas).                 ///
///    ActualizarSitio() replica Velocidades() para un sitio y toca el Fenwick solo en  ///
///    los eventos cuya tasa cambio. Actualizar() ya no toca el Fenwick.                ///
///  Correcciones 2026-12 (ver los comentarios en cada lugar):                          ///
///  - Caja(): el simbolo se leia en un char (desborde de memoria)                      ///
///  - semilla: time(0) + numValue + pid (antes solo time(0): replicas iguales)         ///
///  - potencial(): formula exacta en vez de Brent (ALFA = 0.5, carga y descarga);     ///
///    Newton en logaritmos si ALFA != 0.5; sin NaN si la superficie se llena o vacia   ///
///  - bins: se cierran todos los que pasaron; un bin sin eventos no da NaN             ///
///  - Proceso(): nunca elige un evento de tasa 0; Fenwick reconstruido en cada bin     ///
///  Checkpoint (solo con KMC_CKPT=1 en el entorno): guarda el estado completo en       ///
///  ckpt-<...>-<numValue>.bin cada KMC_CKPT_EVERY s (def 600) y al recibir SIGTERM     ///
///  (sale con rc 3; bajo `timeout` el rc es 124). Relanzar en la misma carpeta retoma  ///
///  exacto (misma trayectoria bit a bit que sin cortar). Al terminar se borra.         ///
///  Fin: al tocar el corte (muoff) o al llegar a TOPE_NOMINAL x el tiempo nominal     ///
///  (antes los arreglos eran de Nbins = 1 x nominal y pasarlo escribia fuera -> NaN). ///
///-------------------------------------------------------------------------------------///

#include "acumulador.h"

#include <algorithm>
#include <cerrno>
#include <csignal>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <iostream>
#include <omp.h>
#include <vector>
#include <string>
#include <fstream>
#include <unistd.h>

#ifdef TIMING
#include <chrono>
#endif

/// DEFINO CONSTANTES
static constexpr int PASTEMP = 1;
static constexpr double NPTS = PASTEMP;
static constexpr int Nbins = 200;  // bins por tiempo nominal (ancho del bin = nominal / Nbins)
static constexpr int TOPE_NOMINAL = 4;  // la corrida puede seguir hasta 4x el tiempo nominal si no toca el corte
static constexpr int NbinsMax = Nbins * TOPE_NOMINAL;
static constexpr int NMUESTRAS = 1;
static constexpr int frames = 0;

/// Galvanostatic parameters — leidos de argv en main()
static double xi_val, el_val;
static double Chi, Ele;
static constexpr double dif_coeff = 3.5e-12;

/// Cell and energy parameters
static constexpr double Ncel_x = 40;
static constexpr double Ncel_y = 20;
static constexpr double Ncel_z = Ncel_x;
static constexpr int Ncel_y_int = Ncel_y;
static constexpr double Nsitu = 1;
static constexpr int Npt = Nsitu * Ncel_x * Ncel_y * Ncel_z;
static constexpr double Np = Npt;
static constexpr double ac = 1.0;
static constexpr double Lx = ac * Ncel_x;
static constexpr double Ly = ac * Ncel_y;
static constexpr double Lz = ac * Ncel_z;
static constexpr int Nvec1 = 6;
static constexpr int Nvec2 = 0;
static constexpr int Nvec3 = 0;
static constexpr double rcorte1 = ac;
static constexpr double rcorte2 = 0.0;
static constexpr double rcorte3 = 0.0;
static constexpr int Nvec = 6;
static constexpr int SinVec = 1;
static constexpr int Nvecij = 10;
static constexpr double Area = Lx * Lz * 1.0e-16;
static constexpr int plano = Nsitu * Ncel_x * Ncel_z;
static constexpr double ce = 1.60217663e-19;
static constexpr double Qmax = Np * ce;
static constexpr double BK = 0.00008617385 * 1000.0;
static constexpr double T = 298.0;
static constexpr double kT = BK * T;
// g (interaccion de Frumkin): 4to argumento opcional, -4 por defecto (valor historico)
static double g_pot = -4.0;
static double J1 = (g_pot / 6.0) * kT;
double J2 = 0.0;

/// Galvanostatic constants — calculados en main() a partir de xi_val, el_val
static double Crate, ic, it, k0;
static constexpr double ds = 1e-8 * ac;
static constexpr double E0 = 0.0;

/// Kinetic parameters
static constexpr double doskT = 2.0 * BK * T;
static constexpr double kdif = 1.0e13;
static constexpr double kads = 1.0e13;
static constexpr double kdes = 1.0e13;
static constexpr double Height_dif =
    -log(dif_coeff / (kdif * ac * ac * 1e-16)) * kT;
static constexpr double Eadif = Height_dif / kT;
static double Height_k0, Eaads;   // dependen de k0 → calculados en main()
static constexpr int Nevento = 8;

/// Galvanostatic — dt y pasobin calculados en main() a partir de ic
static double dt, pasobin, timestep;
static constexpr double muoff = 0.149 * 1000.0;
static double mui;

static double KADS_FACTOR;
static double KDIF_FACTOR;
static constexpr double INV_DOSKT = 1.0 / doskT;

// Factor de simetria de Butler-Volmer para la adsorcion/desorcion (transferencia de carga).
//   adsorcion  ~ exp(     ALFA  * (mui - Es) / kT)
//   desorcion  ~ exp(-(1-ALFA) * (mui - Es) / kT)
// Con ALFA = 0.5 es el modelo de siempre: exp(+-(mui - Es)/2kT).
// Si se cambia ALFA, se cambia en todo el codigo a la vez (tasas y potencial usan el mismo).
static constexpr double ALFA = 0.5;

#define lee_info_en   "CS-40x20x40.xyz"
#define grabaver_en   "ver-kmc.dat"
#define grabaparam_en "parametros.dat"

// Prefijos de archivos de salida — construidos en main() con xi y el
static std::string grabadif_en;
static std::string grabavmd_en;

// Convierte string de parametro a formato seguro para nombre de archivo:
// "-1.5" -> "m1p5",  "0.0" -> "0p0"
static std::string sanitize(const std::string &s) {
  std::string r = s;
  for (char &c : r) {
    if (c == '-') c = 'm';
    else if (c == '.') c = 'p';
  }
  return r;
}

#define ULONGMAX 4294917238.0

// GENERADOR RANDOM
static unsigned int seed[256];
static unsigned int r;
static unsigned char irr;

inline double randomm(void) {
  return (double)(r = seed[irr++] += seed[r >> 24]) / ULONGMAX;
}

inline double randomm_01abierto(void) {
  double result;
  do {
    result = randomm();
  } while ((result <= 0.0) || (result >= 1.0));
  return result;
}

/// VARIABLES GLOBALES
static int j, n, Time_i;
static int Na, Nd, cont2, numvec[Npt][Nevento], numvec2[Npt][Nvec], Nconst,
    Npart, numven[Npt][Nvec1], numven2[Npt][Nvec2], N1[Npt], N2[Npt], N3[Npt],
    ttt;
static int numven3[Npt][Nvec3], surface[plano], bottom[plano],
    bulk[Npt - 2 * plano];
static std::vector<int> NNi_data;
static double dx, dy, dz, CORD[Npt][3], Evento[Npt][Nevento], ti, HI, R22;
static double Tiempo, Ft, Energia[Npt][Nevento];
static double TiempoBin[NbinsMax + 1][2], En, Timetotal, tita2, tita[NbinsMax],
    TiempoMedio[NbinsMax];
static double Nint, Ndint, Ndif, En2, sumaI, It, corriente, CB, mayor, menor,
    MU, counter, nt, TIME, MUi, MUs[NbinsMax];
static int Ocup[Npt];
static int8_t sitio_tipo[Npt];
static bool has_surface_neighbor[Npt];
static int numValue_global = 0;
static unsigned int g_semilla = 1;  // semilla del generador (se elige en main)
static int Ntita[NbinsMax][Ncel_y_int];

static Acumulador<double>* g_acumulador = nullptr;

// Para cada sitio i: lista de sitios p tales que numvec[p][m] == i para algun m
// (vecinos inversos de difusion). Se construye en Vecinos().
static std::vector<std::vector<int>> numvec_inv;
// Para cada sitio i: lista de sitios p tales que numven[p][n] == i para algun n
// (vecinos inversos de energia). Se construye en Vecinos().
static std::vector<std::vector<int>> numven_inv;
static bool g_need_potencial = true;

// Checkpoint (KMC_CKPT=1): g_ckpt vacio = desactivado
static std::string g_ckpt;
static bool g_resume = false;
static volatile sig_atomic_t g_stop = 0;
static void OnSignal(int) { g_stop = 1; }
static void GuardarCheckpoint();
static void CargarCheckpoint();

/// DECLARACIONES DE FUNCIONES
void Caja();
void CajaC();
static void Proceso();
void Vecinos();
static void Velocidades();
static void VelocidadesAds(int ii);
static void VelocidadesDif(int ii, int kk);
static void ActualizarSitio(int i);
void Inicializa_generador();
void Graba();
void Vmd(int numValue);
void Inicial(int numValue);
void Inicial2();
void Difusion();
void GrabaDif(int i, int numValue);
void GrabaVer();
void Carga();
void potencial();

static void Actualizar(int i, int m, double Esitio);
static double CalcularEsitio(int i);
static double TasaAds(double Es);
static double TasaDes(double Es);
static double ResolverMu(double CE, double CF, double mui_previo);
static double CalcularEf(int i, int j);

static FILE *AbrirArchivo(const char *path, const char *modo) {
  FILE *rv = fopen(path, modo);
  if (rv == nullptr) {
    fprintf(stderr, "Error abriendo archivo %s: %s\n", path, strerror(errno));
    exit(1);
  }
  return rv;
}

template <typename T>
static void LeerUnDato(FILE *archivo, const char *fmt, T *salida) {
  int rv = fscanf(archivo, fmt, salida);
  if (rv < 1) {
    fprintf(stderr, "Error leyendo valor formato %s.\n", fmt);
    exit(1);
  }
}

// Wrappers que mantienen el Fenwick tree sincronizado con Evento[][]
inline void ClearEvento(int i) {
  for (int jj = 0; jj < Nevento; ++jj) {
    if (Evento[i][jj] != 0.0) {
      Evento[i][jj] = 0.0;
      g_acumulador->Actualizar(i * Nevento + jj, 0.0);
    }
  }
}

inline void SetEvento(int i, int jj, double val) {
  Evento[i][jj] = val;
  g_acumulador->Actualizar(i * Nevento + jj, val);
}

// -------------------------------------------------------------------------
// [investigacion_soc0] Refresca las tasas de adsorcion/desorcion de TODA la superficie con el mui
// actual. En la version optimizada, al cambiar mui solo se actualizan el sitio tocado y sus vecinos.
static void RefrescarSuperficie() {
  for (int k = 0; k < plano; k++) {
    int s = surface[k];
    double Es = CalcularEsitio(s);
    if (Ocup[s]) SetEvento(s, Nevento - 1, TasaDes(Es));
    else         SetEvento(s, Nevento - 2, TasaAds(Es));
  }
}

int main(int argc, char *argv[]) {

  if (argc < 4) {
    std::cerr << "Uso: " << argv[0] << " <xi> <el> <numValue> [g=-4]" << std::endl;
    return 1;
  }

  // --- Leer parametros de la linea de comandos ---
  xi_val = std::stod(argv[1]);
  el_val = std::stod(argv[2]);
  int numValue = std::stoi(argv[3]);
  std::string g_tag = (argc > 4) ? argv[4] : "-4";
  g_pot = std::stod(g_tag);
  J1 = (g_pot / 6.0) * kT;
  numValue_global = numValue;

  // --- Semilla del generador ---
  // Antes era solo time(0): dos corridas lanzadas en el mismo segundo (p. ej. un array de
  // SLURM con distintos numValue) salian identicas. Ahora se suman numValue y el numero de
  // proceso (pid), que son distintos para cada corrida.
  //   KMC_SEED=<n> en el entorno fija la semilla a mano;  -DFIXEDSEED usa 1, como antes.
#ifndef FIXEDSEED
  g_semilla = (unsigned)time(0) + 1000003u * (unsigned)numValue + 7919u * (unsigned)getpid();
#else
  g_semilla = 1;
#endif
  if (getenv("KMC_SEED")) g_semilla = (unsigned)atol(getenv("KMC_SEED"));

  // --- Calcular cantidades derivadas ---
  Chi       = std::pow(10.0, xi_val);
  Ele       = std::pow(10.0, el_val);
  Crate     = dif_coeff * Ele * 3600.0 / (Ly * Ly * 1e-16);
  ic        = -Crate * Qmax / (Area * 3.6);
  it        = ic * Area / (1000.0 * ce);
  k0        = Chi * std::sqrt(dif_coeff * Crate / 3600.0);
  Height_k0 = -std::log(k0 / (kads * ds)) * kT;
  Eaads     = Height_k0 / kT;
  dt        = std::abs(1000.0 * Qmax / (ic * Area));
  pasobin   = dt / Nbins;
  timestep  = pasobin;

  KADS_FACTOR = kads * std::exp(-Eaads);
  KDIF_FACTOR = kdif * std::exp(-Eadif);

  // --- Construir prefijos de archivos de salida ---
  std::string xi_tag = sanitize(argv[1]);
  std::string el_tag = sanitize(argv[2]);
  grabadif_en = "datos-40x20x40-xi" + xi_tag + "-el" + el_tag + "-g" + g_tag + "-";
  grabavmd_en = "vmd-40x20x40-xi"   + xi_tag + "-el" + el_tag + "-g" + g_tag + "-";

  // --- Registro de parametros ---
  FILE *archivo = AbrirArchivo(grabaparam_en, "a");
  fprintf(archivo,
          "xi=%s el=%s Chi=%g Ele=%g g=%g Ncel_x=%g Ncel_y=%g Ncel_z=%g "
          "muoff=%g NTHREADS=%d numValue=%d semilla=%u\n",
          argv[1], argv[2], Chi, Ele, (double)g_pot,
          (double)Ncel_x, (double)Ncel_y, (double)Ncel_z,
          (double)muoff, omp_get_max_threads(), numValue, g_semilla);
  fclose(archivo);

  if (getenv("KMC_CKPT") && atoi(getenv("KMC_CKPT")) != 0) {
    g_ckpt = "ckpt-40x20x40-xi" + xi_tag + "-el" + el_tag + "-g" + g_tag + "-" +
             std::to_string(numValue) + ".bin";
    g_resume = access(g_ckpt.c_str(), F_OK) == 0;
    signal(SIGTERM, OnSignal);
    signal(SIGINT, OnSignal);
  }
  const double ckpt_every = getenv("KMC_CKPT_EVERY") ? atof(getenv("KMC_CKPT_EVERY")) : 600.0;
  time_t ckpt_last = time(0);

  Caja();
  Vecinos();
  Inicial(numValue);

  g_acumulador = new Acumulador<double>(Npt * Nevento);
  omp_set_num_threads(omp_get_max_threads());

#ifdef TIMING
  auto start = std::chrono::steady_clock::now();
#endif

  for (int NM = 0; NM < NMUESTRAS; NM++) {
    Inicial2();
    int Kk = 0;
    double nn = 1.0;
    Tiempo = 0.0;
    timestep = pasobin;
    ttt = 0;
    Time_i = 0;
    counter = 0.0;
    MUi = 0.0;
    mui = MU = muoff - 1.0;

    CB = kads * exp(-Eaads);
    potencial();
    g_need_potencial = false;
    Velocidades();
    if (g_resume) CargarCheckpoint();

    while (mui < muoff && Time_i < NbinsMax) {
      if (g_stop) {  // SIGTERM/SIGINT: entre pasos el estado es consistente
        if (!g_ckpt.empty()) GuardarCheckpoint();
        return 3;
      }
      Kk++;
      if (g_need_potencial) { potencial(); g_need_potencial = false; RefrescarSuperficie(); }
      Proceso();

#ifdef TIMING
      if (Kk % 1000 == 0) {
        auto end = std::chrono::steady_clock::now();
        std::chrono::duration<double> diff = end - start;
        start = end;
      }
#endif

      if (Tiempo > timestep) {
        // Se cierran TODOS los bins que el tiempo ya paso (antes uno solo por paso: si un
        // paso saltaba dos bins, el cierre quedaba atrasado).
        while (Tiempo > timestep && Time_i < NbinsMax) {
          if (counter > 0) MU = MUi / counter;

          double eventos = TiempoBin[Time_i][1];
          if (eventos > 0) {
            MUs[Time_i] /= eventos;
            tita[Time_i] /= eventos;
          } else {
            // bin sin eventos: se graba el valor de este momento (antes MUs = 0/0 = NaN)
            MUs[Time_i] = mui;
            tita[Time_i] = Nconst;
          }

          GrabaDif(Time_i, numValue);
          Vmd(numValue);
          Time_i++;
          timestep += pasobin;
          counter = MUi = 0.0;
        }

        // Reconstruccion del Fenwick en cada bin: borra el error de redondeo que acumulan
        // las actualizaciones incrementales. Siempre ocurre en el mismo punto de la
        // trayectoria y antes del checkpoint, asi que la reanudacion sigue siendo exacta.
        g_acumulador->Preparar(&Evento[0][0]);

        if (!g_ckpt.empty() && difftime(time(0), ckpt_last) >= ckpt_every) {
          GuardarCheckpoint();
          ckpt_last = time(0);
        }
      }
    }
    Vmd(numValue);
    if (mui < muoff)
      fprintf(stderr, "fin por tope: %d x tiempo nominal sin tocar el corte (E %.4f V)\n", TOPE_NOMINAL, -mui * 1.0e-3);
    else
      fprintf(stderr, "fin por corte en el bin %d (%.3f x tiempo nominal)\n", Time_i, (double)Time_i / Nbins);
  }
  if (!g_ckpt.empty()) remove(g_ckpt.c_str());

  return 0;
}

// -------------------------------------------------------------------------
// PROCESO — sin Preparar() por paso; el Fenwick tree se mantiene incremental
// -------------------------------------------------------------------------
static void Proceso() {
  double sumaV = g_acumulador->TotalAcumulado();

  double R;
  int indice = -1;
  int ii = 0, kk = 0;
  // Se repite el sorteo si:
  //  - indice < 0: R cayo apenas mas alla de la suma del arbol (redondeo)
  //  - el evento elegido tiene tasa 0 (tambien posible por redondeo del arbol)
  do {
    R = randomm_01abierto() * sumaV;
    indice = g_acumulador->Buscar(R);
    if (indice >= 0) {
      ii = indice / Nevento;
      kk = indice % Nevento;
    }
  } while (indice < 0 || Evento[ii][kk] <= 0.0);

  double Rdos = randomm_01abierto();
  ti = -log(Rdos) / sumaV;
  Tiempo += ti;

  switch (kk) {
  case Nevento - 2: { Ocup[ii] = true;  Nconst++; Nint++;  } break;
  case Nevento - 1: { Ocup[ii] = false; Nconst--; Ndint++; } break;
  default:          { Ocup[ii] = false; Ocup[numvec[ii][kk]] = true; Ndif++; } break;
  }

  // potencial() solo se recalcula cuando cambia el estado superficial
  if (kk == Nevento - 2 || kk == Nevento - 1) {
    g_need_potencial = true;
  } else {
    int dest = numvec[ii][kk];
    if (sitio_tipo[ii] == 0 || has_surface_neighbor[ii] ||
        sitio_tipo[dest] == 0 || has_surface_neighbor[dest])
      g_need_potencial = true;
  }

  int dd = static_cast<int>((Tiempo - TiempoBin[0][0]) / pasobin);

  if (dd >= 0 && dd < NbinsMax) {
    TiempoBin[dd][1]++;
    MUs[dd] += mui;
    tita[dd] += Nconst;

  }

  MUi += mui;
  if (kk == Nevento - 2) Na++;
  if (kk == Nevento - 1) Nd++;
  counter++;

  sumaI = 0.0;
  switch (kk) {
  case Nevento - 2: { VelocidadesAds(ii); } break;
  case Nevento - 1: { VelocidadesAds(ii); } break;
  default:          { VelocidadesDif(ii, kk); } break;
  }
}

// -------------------------------------------------------------------------
void Inicial(int numValue) {
  double a;

  Tiempo = ti = sumaI = corriente = HI = Npart = R22 = 0.0;

  Inicializa_generador();
  Na = Nd = 0;

  std::string nombreArchivo = grabadif_en + std::to_string(numValue) + ".dat";
  if (!g_resume) {
    FILE *archivo = AbrirArchivo(nombreArchivo.c_str(), "a");
    fprintf(archivo, "SoC E[V] Tiempo logChi logEle\n");
    fclose(archivo);
  }

  a = 0.0;
  for (int i = 0; i <= NbinsMax; i++) {
    TiempoBin[i][0] = a;
    a += pasobin;
  }

  for (int i = 0; i < NbinsMax; i++) {
    tita[i] = TiempoMedio[i] = MUs[i] = 0.0;
    TiempoBin[i][1] = 0.0;
    std::fill_n(Ntita[i], Ncel_y_int, 0);
  }

  for (int i = 0; i < NbinsMax; i++) {
    TiempoMedio[i] = TiempoBin[i][0] + ((TiempoBin[i + 1][0] - TiempoBin[i][0]) / 2);
  }
}

// -------------------------------------------------------------------------
void Inicial2() {
  Tiempo = ti = sumaI = corriente = Npart = R22 = Nconst = HI = 0.0;

  for (int i = 0; i < Npt; i++) Ocup[i] = false;
  for (int i = 0; i < Npt; i++)
    for (int jj = 0; jj < Nevento; jj++)
      Evento[i][jj] = Energia[i][jj] = 0.0;

  CB = kads * exp(-Eaads);
  Velocidades();
}


// -------------------------------------------------------------------------
// TASAS DE ADSORCION Y DESORCION de un sitio de superficie con energia Es (Butler-Volmer)
//   Con ALFA = 0.5:  TasaAds = KADS_FACTOR * exp((mui - Es)/2kT),  TasaDes = KADS_FACTOR * exp((Es - mui)/2kT)
// -------------------------------------------------------------------------
static double TasaAds(double Es) {
  return KADS_FACTOR * exp(ALFA * (mui - Es - E0) / kT);
}

static double TasaDes(double Es) {
  return KADS_FACTOR * exp(-(1.0 - ALFA) * (mui - Es - E0) / kT);
}

// -------------------------------------------------------------------------
// POTENCIAL
// -------------------------------------------------------------------------
// Galvanostatico: se busca el mui que hace que la corriente neta de la superficie sea 'it':
//
//     it = (desorcion total) - (adsorcion total) = CE * exp(-(1-ALFA)*u) - CF * exp(ALFA*u)
//
//     u  = mui/kT
//     CE = CB * suma sobre sitios de superficie OCUPADOS de exp( (1-ALFA) * Es/kT)
//     CF = CB * suma sobre sitios de superficie VACIOS   de exp(   -ALFA  * Es/kT)
//
// Con I = |it|, siempre hay un flujo que gana:   ganador = perdedor + I
//     carga    (it <= 0): gana la adsorcion  ->  CF*exp(ALFA*u)        = CE*exp(-(1-ALFA)*u) + I
//     descarga (it >  0): gana la desorcion  ->  CE*exp(-(1-ALFA)*u)   = CF*exp(ALFA*u)      + I
//
// ALFA = 0.5: solucion exacta (cuadratica en x = exp(mui/2kT)). Con S = sqrt(I^2 + 4*CF*CE):
//     carga:     mui = +2kT * ln( (I + S) / (2*CF) )
//     descarga:  mui = -2kT * ln( (I + S) / (2*CE) )
//   (en el denominador va el flujo que gana; el numerador suma dos positivos: sin cancelacion)
//
// ALFA != 0.5: no hay formula general -> ResolverMu() (Newton sobre el logaritmo).
//
// Si el flujo que tiene que ganar no existe (superficie llena en carga, vacia en descarga),
// ningun mui da la corriente pedida: se avisa y se termina por corte.
// -------------------------------------------------------------------------
void potencial() {
  double CC = 0.0, CD = 0.0;

  for (int i = 0; i < plano; i++) {
    int ij = surface[i];
    double Es = CalcularEsitio(ij) + E0;
    if (Ocup[ij]) {
      CC += exp((1.0 - ALFA) * Es / kT);   /// Oxidacion (desorcion)
    } else {
      CD += exp(-ALFA * Es / kT);          /// Reduccion (adsorcion)
    }
  }

  double CE = CB * CC;
  double CF = CB * CD;

  if (it <= 0.0 && CF <= 0.0) {
    fprintf(stderr, "potencial(): superficie llena, no hay adsorcion posible -> fin por corte\n");
    mui = muoff;
    return;
  }
  if (it > 0.0 && CE <= 0.0) {
    fprintf(stderr, "potencial(): superficie vacia, no hay desorcion posible -> fin por corte\n");
    mui = muoff;   // para descarga habra que usar el corte que corresponda
    return;
  }

  if (ALFA == 0.5) {
    // ---- solucion exacta ----
    double I = fabs(it);
    double S = sqrt(I * I + 4.0 * CF * CE);
    if (it <= 0.0) {
      mui = doskT * log((I + S) / (2.0 * CF));     // CARGA
    } else {
      mui = -doskT * log((I + S) / (2.0 * CE));    // DESCARGA
    }
  } else {
    // ---- ALFA != 0.5: Newton ----
    mui = ResolverMu(CE, CF, mui);
  }
}

// -------------------------------------------------------------------------
// Resuelve  it = CE*exp(-(1-ALFA)*u) - CF*exp(ALFA*u)  (u = mui/kT) para ALFA != 0.5.
// Con I = |it|:  ganador(u) = perdedor(u) + I,  con
//     carga:     ganador = CF*exp(ALFA*u)        perdedor = CE*exp(-(1-ALFA)*u)
//     descarga:  ganador = CE*exp(-(1-ALFA)*u)   perdedor = CF*exp(ALFA*u)
// Se escribe ganador = Cg*exp(pg*u), perdedor = Cp*exp(pp*u), y se toma logaritmo:
//     F(u) = ln(Cg) + pg*u - ln( Cp*exp(pp*u) + I ) = 0
//     F'(u) = pg - pp * P/(P + I),   P = Cp*exp(pp*u)
// F' esta acotada lejos de cero (entre ALFA y 1 en carga, entre -1 y -(1-ALFA) en descarga)
// y F es concava: Newton converge desde cualquier punto (2-8 iteraciones; ~2 desde el mui
// del paso anterior). Requiere Cg > 0, que potencial() ya verifico.
// -------------------------------------------------------------------------
static double ResolverMu(double CE, double CF, double mui_previo) {
  double I = fabs(it);
  double Cg, pg, Cp, pp;

  if (it <= 0.0) {   // CARGA: gana la adsorcion
    Cg = CF;  pg = ALFA;
    Cp = CE;  pp = -(1.0 - ALFA);
  } else {           // DESCARGA: gana la desorcion
    Cg = CE;  pg = -(1.0 - ALFA);
    Cp = CF;  pp = ALFA;
  }

  double u = mui_previo / kT;   // arranco desde el mui del paso anterior
  for (int iter = 0; iter < 100; iter++) {
    double P  = Cp * exp(pp * u);             // flujo que pierde
    double F  = log(Cg) + pg * u - log(P + I);
    double dF = pg - pp * P / (P + I);
    double u_nuevo = u - F / dF;

    if (fabs(u_nuevo - u) < 1e-13 * (1.0 + fabs(u))) return u_nuevo * kT;
    u = u_nuevo;
  }
  fprintf(stderr, "ResolverMu(): no convergio en 100 iteraciones (no deberia pasar)\n");
  return u * kT;
}

// -------------------------------------------------------------------------
// VECINOS
// -------------------------------------------------------------------------
void Vecinos() {
  int n, n1, n2, n3, n4;
  double r2, dx2, dy2;
  int Nvec = 6;
  mayor = 0.0;
  menor = 1e5;

  for (int i = 0; i < Npt; i++) {
    if (CORD[i][1] > mayor) mayor = CORD[i][1];
    if (CORD[i][1] < menor) menor = CORD[i][1];
    for (int jj = 0; jj < Nvec; jj++) numvec[i][jj] = -1;
  }

  n = n1 = n2 = 0;
  for (int i = 0; i < Npt; i++) {
    if (CORD[i][1] < menor + 0.1) { surface[n++] = i; }
    if (CORD[i][1] > mayor - 0.1) { bottom[n1++] = i; }
    if ((CORD[i][1] < mayor) && (CORD[i][1] > menor)) { bulk[n2++] = i; }
  }

  for (int i = 0; i < Npt; i++) {
    if      (CORD[i][1] < menor + 0.1) sitio_tipo[i] = 0;
    else if (CORD[i][1] > mayor - 0.1) sitio_tipo[i] = 2;
    else                               sitio_tipo[i] = 1;
  }

  auto BuildNeighbors = [&](int site) {
    int count = 0;
    N1[site] = 0;
    for (int jj = 0; jj < Npt; jj++) {
      dx = fabs(CORD[site][0] - CORD[jj][0]);
      dy = fabs(CORD[site][1] - CORD[jj][1]);
      dz = fabs(CORD[site][2] - CORD[jj][2]);
      if (dz > 0.5 * Lz) dz = Lz - dz;
      if (dx > 0.5 * Lx) dx = Lx - dx;
      double radio = sqrt((dx * dx) + (dy * dy) + (dz * dz));
      if (site != jj && radio < rcorte1 + 0.1) {
        numvec[site][count] = jj;
        numven[site][N1[site]] = jj;
        count++;
        N1[site]++;
      }
    }
  };

  for (int i = 0; i < plano; i++)            BuildNeighbors(surface[i]);
  for (int i = 0; i < plano; i++)            BuildNeighbors(bottom[i]);
  for (int i = 0; i < Npt - 2 * plano; i++) BuildNeighbors(bulk[i]);

  for (int i = 0; i < Npt; i++) {
    has_surface_neighbor[i] = false;
    for (int k = 0; k < N1[i]; k++) {
      if (sitio_tipo[numven[i][k]] == 0) { has_surface_neighbor[i] = true; break; }
    }
  }

  // VECINOS INVERSOS DE DIFUSION
  // numvec_inv[i] = lista de sitios p que tienen a i como destino difusivo.
  // Cota: N1[p] (en la red cubica simple los vecinos de difusion y de energia son los
  // mismos: 5 en superficie y fondo, 6 en el bulk).
  numvec_inv.assign(Npt, std::vector<int>());
  for (int p = 0; p < Npt; ++p) {
    for (int m = 0; m < N1[p]; ++m) {
      int dest = numvec[p][m];
      if (dest >= 0) numvec_inv[dest].push_back(p);
    }
  }

  // VECINOS INVERSOS DE ENERGIA
  // numven_inv[i] = lista de sitios p que tienen a i como vecino de energia
  numven_inv.assign(Npt, std::vector<int>());
  for (int p = 0; p < Npt; ++p) {
    for (int n = 0; n < N1[p]; ++n) {
      int dest = numven[p][n];
      if (dest >= 0) numven_inv[dest].push_back(p);
    }
  }
}

// -------------------------------------------------------------------------
static double CalcularEsitio(int i) {
  double Esitio = 0.0;
  const int n1 = N1[i];
  const int* __restrict__ vecinos = numven[i];
  for (int kn = 0; kn < n1; kn++) if (Ocup[vecinos[kn]]) Esitio += J1;
  return Esitio;
}

static double CalcularEf(int i, int jj) {
  double Ef = 0.0;
  const int n1 = N1[jj];
  const int* __restrict__ vecinos = numven[jj];
  for (int kn = 0; kn < n1; kn++) if (Ocup[vecinos[kn]]) Ef += J1;
  return Ef;
}

// Actualizar sincroniza Evento[][] y el Fenwick tree
static void Actualizar(int i, int m, double Esitio) {
  int jv = numvec[i][m];
  if (!Ocup[jv]) {
    double dE = CalcularEf(i, jv) - J1 - Esitio;   // - J1: no contar al propio ion que salta
    Energia[i][m] = dE;
    Evento[i][m] = KDIF_FACTOR * exp(-dE * INV_DOSKT);
    // el Fenwick lo sincroniza quien llama: Velocidades() con Preparar(), ActualizarSitio() al final
  }
}

// -------------------------------------------------------------------------
static void Velocidades() {
  double sumaI = 0.0;
  #pragma omp parallel for schedule(static)
  for (int i = 0; i < Npt; i++)
    for (int jj = 0; jj < Nevento; jj++)
      Evento[i][jj] = Energia[i][jj] = 0.0;

  for (int i = 0; i < plano; i++) {
    int s = surface[i];
    double Esitio = CalcularEsitio(s);
    if (Ocup[s]) {
      for (int jj = 0; jj < Nvec - SinVec; jj++) Actualizar(s, jj, Esitio);
      double E_des = -(Esitio + E0);
      Energia[s][Nevento - 1] = E_des;
      Evento[s][Nevento - 1] = TasaDes(Esitio);
      sumaI += Evento[s][Nevento - 1];
    } else {
      double E_ads = Esitio + E0;
      Energia[s][Nevento - 2] = E_ads;
      Evento[s][Nevento - 2] = TasaAds(Esitio);
      sumaI += Evento[s][Nevento - 2];
    }
  }

  for (int i = 0; i < plano; i++) {
    int b = bottom[i];
    double Esitio = CalcularEsitio(b);
    if (Ocup[b]) for (int jj = 0; jj < Nvec - SinVec; jj++) Actualizar(b, jj, Esitio);
  }

  for (int i = 0; i < Npt - 2 * plano; i++) {
    int bk = bulk[i];
    double Esitio = CalcularEsitio(bk);
    if (Ocup[bk]) for (int jj = 0; jj < Nvec; jj++) Actualizar(bk, jj, Esitio);
  }
  g_acumulador->Preparar(&Evento[0][0]);
  g_need_potencial = true;
}

// -------------------------------------------------------------------------
// Recalcula todos los eventos de un sitio i. Replica la logica de Velocidades() para ese sitio.
static void ActualizarSitio(int i) {
  // guardo las tasas viejas para despues saber cuales cambiaron
  double viejo[Nevento];
  for (int m = 0; m < Nevento; m++) {
    viejo[m] = Evento[i][m];
    Evento[i][m] = 0.0;
    Energia[i][m] = 0.0;
  }

  double Esitio = CalcularEsitio(i);

  if (sitio_tipo[i] == 0) {          /// PRIMER PLANO
    if (Ocup[i]) {
      for (int jj = 0; jj < Nvec - SinVec; jj++) Actualizar(i, jj, Esitio);
      double E_des = -(Esitio + E0);
      Energia[i][Nevento - 1] = E_des;
      Evento[i][Nevento - 1] = TasaDes(Esitio);
    } else {
      double E_ads = Esitio + E0;
      Energia[i][Nevento - 2] = E_ads;
      Evento[i][Nevento - 2] = TasaAds(Esitio);
    }
  } else if (sitio_tipo[i] == 2) {   /// ULTIMO PLANO
    if (Ocup[i]) for (int jj = 0; jj < Nvec - SinVec; jj++) Actualizar(i, jj, Esitio);
  } else {                           /// RESTO
    if (Ocup[i]) for (int jj = 0; jj < Nvec; jj++) Actualizar(i, jj, Esitio);
  }

  // Fenwick: solo los eventos cuya tasa cambio (en la mayoria de los sitios no cambia nada)
  for (int m = 0; m < Nevento; m++) {
    if (Evento[i][m] != viejo[m]) {
      g_acumulador->Actualizar(i * Nevento + m, Evento[i][m]);
    }
  }
}

// -------------------------------------------------------------------------
// LISTA DE SITIOS AFECTADOS (sin repetidos)
//   lista_afectados[0 .. n_afectados-1] : los sitios a recalcular en este paso
//   marca[s] == sello                    : el sitio s ya esta en la lista de este paso
// En cada paso se aumenta 'sello', y asi todas las marcas viejas dejan de valer sin
// tener que borrar el arreglo marca[] entero.
// -------------------------------------------------------------------------
static int lista_afectados[128];
static int n_afectados = 0;
static long long marca[Npt];
static long long sello = 0;

static void EmpezarLista() {
  sello++;
  n_afectados = 0;
}

static void AgregarALista(int s) {
  if (marca[s] != sello) {
    marca[s] = sello;
    lista_afectados[n_afectados] = s;
    n_afectados++;
  }
}

// Agrega a la lista todos los sitios cuyos eventos dependen de la ocupacion de 'centro'.
//
// En esta red el salto p -> v tiene dE = Ef(v) - J1 - Esitio(p), con Ef(v) y Esitio(p)
// sumas de J1 sobre los vecinos ocupados (numven) de v y de p; ads/des de un sitio de
// superficie dependen de su Esitio. Cuando Ocup[centro] cambia:
//
// A) cambian los eventos del propio centro                            -> recalcular centro.
// B) cambia Esitio de cada v que tiene a centro como vecino energetico -> recalcular v.
//    (tambien cambia su ads/des si v es de superficie)
// C) cambia dE(p -> centro) para p que apunta difusivamente a centro   -> recalcular p.
//    (el salto se habilita o se bloquea)
// D) cambia Ef(v) para v en numven_inv[centro], y con eso dE(p -> v) para todo p que
//    apunta a v -> recalcular p.  <- ESTA ES LA 2a CAPA que faltaba en la version anterior.
// E) lo mismo con v en numven[centro]. En la red cubica simple numven es simetrico, asi que
//    E coincide con B y D; se deja para seguir la misma estructura (la lista no repite).
// (F) del codigo EAM (vecinos de vecinos por el embedding) NO hace falta aqui: la energia es
//    de pares a primeros vecinos, asi que dE(p -> w) no depende de sitios a distancia 2 de w.
static void AgregarAfectados(int centro) {

  // (A) el propio centro
  AgregarALista(centro);

  // (C) sitios que apuntan difusivamente a centro
  for (int p : numvec_inv[centro]) {
    AgregarALista(p);
  }

  // (B) + (D): sitios que tienen a centro como vecino energetico
  // y sitios que apuntan difusivamente a ellos
  for (int v : numven_inv[centro]) {
    AgregarALista(v);                   // (B)
    for (int p : numvec_inv[v]) {       // (D)
      AgregarALista(p);
    }
  }

  // (E): vecinos energeticos directos de centro
  // y sitios que apuntan difusivamente a ellos (repite B y D en esta red)
  for (int n = 0; n < N1[centro]; ++n) {
    int v = numven[centro][n];
    AgregarALista(v);
    for (int p : numvec_inv[v]) {
      AgregarALista(p);
    }
  }
}

// -------------------------------------------------------------------------
// Adsorcion o desorcion en ii: en la red cubica simple son 25 sitios como maximo
static void VelocidadesAds(int ii) {
  EmpezarLista();
  AgregarAfectados(ii);

  for (int k = 0; k < n_afectados; k++) {
    ActualizarSitio(lista_afectados[k]);
  }
}

// -------------------------------------------------------------------------
// Salto ii -> jj: en la red cubica simple son 38 sitios como maximo
static void VelocidadesDif(int ii, int kk) {
  int jj = numvec[ii][kk];   // destino del salto (ya ocupado)

  EmpezarLista();
  AgregarAfectados(ii);
  AgregarAfectados(jj);

  for (int k = 0; k < n_afectados; k++) {
    ActualizarSitio(lista_afectados[k]);
  }
}

// -------------------------------------------------------------------------
// I/O
// -------------------------------------------------------------------------
void GrabaDif(int i, int numValue) {
  std::string nombreArchivo = grabadif_en + std::to_string(numValue) + ".dat";
  FILE *archivo = AbrirArchivo(nombreArchivo.c_str(), "a");
  fprintf(archivo, "%f %f %f %f %f\n", (tita[i] / (Npt)),
          (float)(-MUs[i] * 1.0e-3), (float)(TiempoMedio[i]),
          log10(Chi), log10(Ele));
  fclose(archivo);
}

void GrabaVer() {
  float NNN = Nconst;
  FILE *archivo = AbrirArchivo(grabaver_en, "a");
  fprintf(archivo, "%f %f %f %f %f %f %f %f %f %f %f %d %d %d \n",
          (float)(Tiempo), (float)(-mui * 1e-3), (float)(NNN / Npt),
          (float)(ic), (float)(Nconst), (float)(Nint), (float)(Ndint),
          (float)(Ndif), (float)(HI), (float)(Eadif * kT), (float)(Eaads * kT),
          (int)(Lx * ac / 5.0), (int)(Ly * ac / 5.0), (int)(Npt * ac / 5.0));
  fclose(archivo);
}

void Inicializa_generador(void) {
  srand(g_semilla);  // la semilla se elige en main()
  irr = 1;
  for (int i = 0; i < 256; ++i) seed[i] = rand();
  r = seed[0];
  for (int i = 0; i < 70000; ++i) r = seed[irr++] += seed[r >> 24];
}

// -------------------------------------------------------------------------
// CHECKPOINT: todo lo que Proceso() y el bloque de bins leen o acumulan. Energia[][] no hace falta
// (solo se escribe). Se escribe a .tmp y se renombra: un corte a mitad de escritura no lo rompe.
// -------------------------------------------------------------------------
static const int CKPT_VERSION = 3;  // 2: arreglos de NbinsMax; 3: afectados con 2a capa (los v2 traen tasas viejas)

template <typename T>
static bool Rw(FILE *f, T *p, size_t n, bool escribir) {
  return (escribir ? fwrite(p, sizeof(T), n, f) : fread(p, sizeof(T), n, f)) == n;
}

static bool CheckpointIO(FILE *f, bool escribir) {
  int ver = CKPT_VERSION, npt = Npt, nb = NbinsMax;
  double prm[3] = {xi_val, el_val, g_pot};
  bool ok = Rw(f, &ver, 1, escribir) && Rw(f, &npt, 1, escribir) && Rw(f, &nb, 1, escribir) &&
            Rw(f, prm, 3, escribir);
  if (!ok || ver != CKPT_VERSION || npt != Npt || nb != NbinsMax || prm[0] != xi_val ||
      prm[1] != el_val || prm[2] != g_pot) {
    fprintf(stderr, "checkpoint %s: no corresponde a esta corrida\n", g_ckpt.c_str());
    return false;
  }
  return Rw(f, seed, 256, escribir) && Rw(f, &r, 1, escribir) && Rw(f, &irr, 1, escribir) &&
         Rw(f, Ocup, Npt, escribir) && Rw(f, &Evento[0][0], (size_t)Npt * Nevento, escribir) &&
         Rw(f, &Tiempo, 1, escribir) && Rw(f, &timestep, 1, escribir) &&
         Rw(f, &Time_i, 1, escribir) && Rw(f, &counter, 1, escribir) && Rw(f, &MUi, 1, escribir) &&
         Rw(f, &MU, 1, escribir) && Rw(f, &mui, 1, escribir) && Rw(f, &Nconst, 1, escribir) &&
         Rw(f, &Nint, 1, escribir) && Rw(f, &Ndint, 1, escribir) && Rw(f, &Ndif, 1, escribir) &&
         Rw(f, &Na, 1, escribir) && Rw(f, &Nd, 1, escribir) &&
         Rw(f, &TiempoBin[0][0], (size_t)(NbinsMax + 1) * 2, escribir) && Rw(f, MUs, NbinsMax, escribir) &&
         Rw(f, tita, NbinsMax, escribir) && Rw(f, &g_need_potencial, 1, escribir) &&
         (escribir ? g_acumulador->Guardar(f) : g_acumulador->Cargar(f));
}

static void GuardarCheckpoint() {
  std::string tmp = g_ckpt + ".tmp";
  FILE *f = AbrirArchivo(tmp.c_str(), "wb");
  bool ok = CheckpointIO(f, true);
  ok = (fclose(f) == 0) && ok;
  if (!ok || rename(tmp.c_str(), g_ckpt.c_str()) != 0) {
    fprintf(stderr, "Error grabando checkpoint %s\n", g_ckpt.c_str());
    remove(tmp.c_str());
  }
}

static void CargarCheckpoint() {
  FILE *f = AbrirArchivo(g_ckpt.c_str(), "rb");
  if (!CheckpointIO(f, false)) {
    fprintf(stderr, "Error leyendo checkpoint %s\n", g_ckpt.c_str());
    exit(1);
  }
  fclose(f);
  // datos-*.dat: encabezado + los Time_i bins grabados al momento del checkpoint (lo que se haya
  // grabado despues se vuelve a calcular)
  std::string nombre = grabadif_en + std::to_string(numValue_global) + ".dat";
  std::ifstream in(nombre);
  std::vector<std::string> lineas;
  std::string l;
  while ((int)lineas.size() < Time_i + 1 && std::getline(in, l)) lineas.push_back(l);
  in.close();
  std::ofstream out(nombre, std::ios::trunc);
  for (auto &x : lineas) out << x << "\n";
  fprintf(stderr, "retomado de %s: bin %d, SoC %.4f, t=%g s\n", g_ckpt.c_str(), Time_i,
          (double)Nconst / Npt, Tiempo);
}

void Vmd(int numValue) {
  // trayectoria solo con KMC_VMD=1 (pesa 100+ MB por corrida y castiga el BeeGFS del home)
  static const bool vmd_on = getenv("KMC_VMD") && atoi(getenv("KMC_VMD")) != 0;
  if (!vmd_on) return;
  std::string nombreVmd = grabavmd_en + std::to_string(numValue) + ".xyz";
  FILE *archivo1 = AbrirArchivo(nombreVmd.c_str(), "a");
  fprintf(archivo1, "%d \n", (int)(Npt));
  fprintf(archivo1, "\n");
  for (int i = 0; i < Npt; i++) {
    if (Ocup[i]) {
      if (CORD[i][1] == 0) {
        fprintf(archivo1, "O %4.5f %4.5f %4.5f\n",
                (float)(CORD[i][0]), (float)(CORD[i][1]), (float)(CORD[i][2]));
      } else {
        fprintf(archivo1, "Li %4.5f %4.5f %4.5f\n",
                (float)(CORD[i][0]), (float)(CORD[i][1]), (float)(CORD[i][2]));
      }
    } else {
      fprintf(archivo1, "C %4.5f %4.5f %4.5f\n",
              (float)(CORD[i][0]), (float)(CORD[i][1]), (float)(CORD[i][2]));
    }
  }
  fclose(archivo1);
}

void Carga() {
  int e1;
  int E;
  double B, C, D;
  char Li[4];

  FILE *archivo1 = AbrirArchivo(lee_info_en, "r");

  for (int jj = 0; jj < frames; jj++) {
    LeerUnDato(archivo1, "%d", &E);
    fscanf(archivo1, "\n");
    for (int ii = 0; ii < Npt; ii++) {
      LeerUnDato(archivo1, "%3s", Li);
      LeerUnDato(archivo1, "%le", &B);
      LeerUnDato(archivo1, "%le", &C);
      LeerUnDato(archivo1, "%le", &D);
    }
  }
  e1 = 0;
  LeerUnDato(archivo1, "%d", &E);
  fscanf(archivo1, "\n");
  for (int ii = 0; ii < Npt; ii++) {
    LeerUnDato(archivo1, "%3s", Li);
    LeerUnDato(archivo1, "%le", &B);
    LeerUnDato(archivo1, "%le", &C);
    LeerUnDato(archivo1, "%le", &D);
    if (D < 0.0) {
      Ocup[ii] = false;
    } else {
      Ocup[ii] = true;
      e1++;
    }
  }
  fclose(archivo1);
  Nconst = e1;
}

void Caja() {
  int E;
  double B, C, D;
  char Li[16];  // antes "char Li;": leer "Cu" con %s escribia 3 bytes en 1 (desborde de memoria)
  FILE *archivo1 = AbrirArchivo(lee_info_en, "r");

  LeerUnDato(archivo1, "%d", &E);
  if (E != Npt) {
    fprintf(stderr, "%s tiene %d sitios, pero el programa espera Npt = %d\n", lee_info_en, E, Npt);
    exit(1);
  }
  for (int ii = 0; ii < Npt; ii++) {
    LeerUnDato(archivo1, "%15s", Li);   // simbolo (no se usa)
    LeerUnDato(archivo1, "%le", &B); CORD[ii][0] = B;
    LeerUnDato(archivo1, "%le", &C); CORD[ii][1] = C;
    LeerUnDato(archivo1, "%le", &D); CORD[ii][2] = D;
  }
  fclose(archivo1);
}
