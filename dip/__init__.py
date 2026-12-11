"""Codigo propio de la tesis para el pipeline Deep Image Prior (DIP).

El codigo original de deep-image-prior vive en `dip/models/` y `dip/utils/`
(sin modificar); estos modulos son lo que escribimos encima.

Modulos:
  - restoration    : runner unificado de restauracion (inpainting DIP), gris o RGB,
                     imagen con mascara Bernoulli. Reemplaza a los antiguos
                     restoration.py / restorationGRIS.py / restorationRGB.py.
  - metrics        : PSNR / SSIM / MAE y el mapa de error absoluto.
  - frontier_mask  : mascaras no uniformes (frontera / spread / uniform) para MASK_PATH.
  - synthetic_targets : imagenes sinteticas de prueba (gauss, rosenbrock, ...).
  - sample_points  : elige un subconjunto disperso de puntos (xi, l) de la
                     grilla del diagrama de fases para correr KMC real.

Todos se ejecutan como modulo desde la raiz del repo, p. ej.:
    ./venv/bin/python -m dip.restoration
"""
