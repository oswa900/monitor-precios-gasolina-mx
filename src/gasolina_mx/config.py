"""Constantes del proyecto: fuentes, reglas de validación y definición del tope."""

# Fuentes públicas, sin registro ni llave.
URL_PRECIOS = "https://publicacionexterna.azurewebsites.net/publicaciones/prices"
URL_ESTACIONES = "https://publicacionexterna.azurewebsites.net/publicaciones/places"
URL_INEGI_MUNICIPIOS = "https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/{cve_ent}"
URL_INEGI_ESTADOS = "https://gaia.inegi.org.mx/wscatgeo/v2/mgee/"
USER_AGENT = "gasolina-mx/0.1 (proyecto de portafolio con datos abiertos)"

PRODUCTOS = ("regular", "premium", "diesel")
NOMBRE_PRODUCTO = {"regular": "Magna", "premium": "Premium", "diesel": "Diésel"}

# Acuerdo voluntario entre el Gobierno federal y los gasolineros (desde el 27-feb-2025):
# Magna por debajo de $24/L y diésel por debajo de $27/L. Premium no tiene precio de referencia.
TOPES = {"regular": 24.00, "diesel": 27.00}

# Un precio fuera de este rango no es plausible para un litro en México en 2025-2026.
# La CRE publica valores como 0.01 o 1 que funcionan como marcadores, no como precios.
PRECIO_MIN = 15.0
PRECIO_MAX = 40.0

# Caja que contiene a México (lon_min, lat_min, lon_max, lat_max), con margen.
CAJA_MEXICO = (-118.6, 14.3, -86.5, 32.9)

# Una estación fuera de todo polígono municipal (p. ej. en la costa) se asigna al municipio
# más cercano solo si está a esta distancia o menos.
DISTANCIA_MAX_CERCANO_M = 2_000
CRS_METRICO = "EPSG:6372"  # Mexico ITRF2008 / LCC, el que usa el INEGI

# Rankings: un municipio o razón social con menos estaciones se muestra, pero no se ordena.
MIN_ESTACIONES_RANKING = 10
MIN_ESTACIONES_RAZON_SOCIAL = 5

# Predicción: no se publica nada antes de tener este historial diario.
MIN_DIAS_PREDICCION = 56
HORIZONTE_DIAS = 7
