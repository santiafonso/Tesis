"""Genera el archivo de red CS-<Nx>x<Ny>x<Nz>.xyz que lee el KMC al arrancar.

Uso (desde cualquier carpeta; escribe en la actual):
    python generar_red.py 40 20        # -> CS-40x20x40.xyz (Nz = Nx, la superficie es Nx x Nx)
    python generar_red.py 60 40        # -> CS-60x40x60.xyz, para tamano_red/kmc_tam.cpp con -DNX=60 -DNY=40

Formato: cantidad de sitios, una linea vacia y un sitio por linea ("Cu x y z", z varia mas rapido).
Para 40x20x40 da exactamente el CS-40x20x40.xyz que acompana al codigo.
"""
import sys

nx, ny = int(sys.argv[1]), int(sys.argv[2])
nz = nx
with open("CS-%dx%dx%d.xyz" % (nx, ny, nz), "w") as f:
    f.write("%d\n\n" % (nx * ny * nz))
    for x in range(nx):
        for y in range(ny):
            for z in range(nz):
                f.write("Cu %f %f %f\n" % (x, y, z))
