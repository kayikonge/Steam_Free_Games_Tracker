"""
API
"""

from __future__ import annotations

import logging
import time
from typing import Any

import requests

# Link api de GamerPower
API_URL = "https://www.gamerpower.com/api/giveaways"
# Timeout y reintentos por defecto, conexión 5s, lectura 20s
DEFAULT_TIMEOUT = (5, 20)  
# Total de intentos por defecto
DEFAULT_MAX_RETRIES = 3

# Configuración del logger, para registrar reintentos, éxitos y errores
logger = logging.getLogger(__name__)

# Cuando no válida, se lanza mensaje de error
class GamerPowerAPIError(RuntimeError):
    pass

# Función para calcular el tiempo de espera antes de reintentar
# 1) Si el servidor envía la cabecera "Retry-After" con un número, se usa ese número.
# 2) Si no, se usa "backoff exponencial": 1s, 2s, 4s, 8s... hasta un máximo de 30s.
def _get_retry_delay(response: requests.Response | None, attempt: int) -> float:
    
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                # número válido, se usa ese número.
                return max(1.0, min(float(retry_after), 30.0))
            except ValueError:
                # número no válido, pass
                pass
    # vez 0 con 1s, vez 1 con 2s, vez 2 con 4s, vez 3 con 8s, vez 4 con 16s, vez 5 con 30s (límite)
    return min(2.0**attempt, 30.0)

# Descarga la lista de giveaways activos desde la API de GamerPower
def fetch_giveaways(
    platform: str = "steam",
    giveaway_type: str = "game",
    sort_by: str = "date",
    timeout: tuple[float, float] = DEFAULT_TIMEOUT,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> list[dict[str, Any]]:

    if max_retries < 1:
        raise ValueError("max_retries must be at least 1")

    #se añaden a la URL como query string
    params = {
        "platform": platform,
        "type": giveaway_type,
        "sort-by": sort_by,
    }

    #formato JSON e identificación del cliente
    headers = {
        "Accept": "application/json",
        "User-Agent": "SteamFreeGamesTracker/0.1 (educational project)",
    }

    #reutiliza conexiones
    with requests.Session() as session:
        session.headers.update(headers)

        for attempt in range(max_retries):
            response: requests.Response | None = None

            try:
                response = session.get(
                    API_URL,
                    params=params,
                    timeout=timeout,
                )

                # 201 para indicar que no hay giveaways activos, según la documentación de la API.
                if response.status_code == 201:
                    logger.info("The API returned no active giveaways.")
                    return []

                # 429 request limita, 500-599 error del servidor, reintentos
                if response.status_code == 429 or 500 <= response.status_code <= 599:
                    if attempt < max_retries - 1:
                        delay = _get_retry_delay(response, attempt)
                        logger.warning(
                            "Temporary API response HTTP %s. Retry %s/%s in %.1f seconds.",
                            response.status_code,
                            attempt + 1,
                            max_retries - 1,
                            delay,
                        )
                        time.sleep(delay)
                        continue

                #raise_for_status lanza HTTPError para 4xx y 5xx
                response.raise_for_status()

                try:
                    payload = response.json()  # Convierte el cuerpo a objeto Python
                except ValueError as exc:
                    raise GamerPowerAPIError(
                        "The API responded successfully, but the body was not valid JSON."
                    ) from exc # Convierte error de JSON en excepción propia.

                # La API puede devolver un objeto con "giveaways" o "data" en lugar de una lista directamente
                if isinstance(payload, dict):
                    payload = payload.get("giveaways", payload.get("data"))

                # debe ser una lista de objetos
                if payload is None:
                    return []

                # Validación de la estructura de la respuesta
                if not isinstance(payload, list):
                    raise GamerPowerAPIError(
                        "Unexpected API response: expected a list of giveaways."
                    )

                # Validación de cada elemento de la lista
                if not all(isinstance(item, dict) for item in payload):
                    raise GamerPowerAPIError(
                        "Unexpected API response: one or more giveaway records are not objects."
                    )

                # Registro de éxito y retorno de la lista de giveaways
                logger.info(
                    "Retrieved %s giveaway record(s) for platform=%s, type=%s.",
                    len(payload),
                    platform,
                    giveaway_type,
                )
                return payload

            # Manejo de errores de red y reintentos
            except (requests.Timeout, requests.ConnectionError) as exc:
                if attempt < max_retries - 1:
                    delay = _get_retry_delay(response, attempt)
                    logger.warning(
                        "Network problem (%s). Retry %s/%s in %.1f seconds.",
                        exc.__class__.__name__,
                        attempt + 1,
                        max_retries - 1,
                        delay,
                    )
                    time.sleep(delay)
                    continue

                # Si se alcanza el máximo de reintentos, se lanza un error
                raise GamerPowerAPIError(
                    f"Could not connect to GamerPower after {max_retries} attempt(s)."
                ) from exc

            # Manejo de errores HTTP 
            except requests.HTTPError as exc:
                status = response.status_code if response is not None else "unknown"
                raise GamerPowerAPIError(
                    f"GamerPower returned HTTP {status}: {exc}"
                ) from exc

            # Manejo de otros errores de solicitud
            except requests.RequestException as exc:
                raise GamerPowerAPIError(f"Request failed: {exc}") from exc

    # Si se sale del bucle sin retornar, significa que no se pudo completar la solicitud
    raise GamerPowerAPIError("The API request could not be completed.")

# Función principal para pruebas manuales
def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    # Se intenta obtener los giveaways y se maneja cualquier error
    try:
        giveaways = fetch_giveaways()
    except GamerPowerAPIError as exc:
        logger.error("API collection failed: %s", exc)
        raise SystemExit(1) from exc

    print(f"Found {len(giveaways)} active Steam game giveaway(s).")

    # Muestra los primeros 10 giveaways con título, fecha de finalización y URL de la página de reclamo
    for number, giveaway in enumerate(giveaways[:10], start=1):
        title = giveaway.get("title", "Unknown title")
        end_date = giveaway.get("end_date", "N/A")
        url = giveaway.get("open_giveaway_url", "N/A")
        print(f"{number}. {title} | End: {end_date}")
        print(f"   Claim page: {url}")

# Punto de entrada del script, terminal comando: python tracker/api_client.py
if __name__ == "__main__":
    main()
