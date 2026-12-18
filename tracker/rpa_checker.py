
"""
Playwright RPA
"""

import logging
import re
import sqlite3
from pathlib import Path
from typing import Any

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
    Error as PlaywrightError
)

from tracker.api_client import (
    fetch_giveaways,
    GamerPowerAPIError
)

from tracker.database import (
    save_rpa_run,
    get_all_rpa_runs
)

# Directorio raíz del proyecto
ROOT_DIR = Path(__file__).resolve().parents[1]

SCREENSHOT_DIR = ROOT_DIR / "screenshots"
LOG_DIR = ROOT_DIR / "logs"

BROWSER_PROFILE_DIR = (
    ROOT_DIR / "data" / "playwright_profile"
)

# URL de la página
HOMEPAGE_URL = "https://www.gamerpower.com/"
STEAM_PAGE_PATTERN = "**/giveaways/steam"

DEFAULT_TIMEOUT = 15000

logger = logging.getLogger(__name__)

# Excepciones personalizadas para errores de scraping y RPA
class RPAError(RuntimeError):
    pass

# Funcion para crear directorios necesarios para capturas de pantalla y perfiles de navegador
def create_directories() -> None:

    BROWSER_PROFILE_DIR.mkdir(
    parents=True,
    exist_ok=True
    )

    SCREENSHOT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

# "Hello, World! 2026"a "hello_world_2026"
def create_filename(title: str) -> str:

    filename = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        title
    )

    return filename.strip("_").lower()

# Función para ejecutar el flujo de trabajo de RPA
def run_rpa_workflow(
    target_title: str,
    headless: bool = False
) -> dict[str, Any]:
    """
    Navega por GamerPower utilizando interacciones reales con la interfaz del navegador.

    Flujo de trabajo:
        1. Abrir la página de inicio.
        2. Hacer clic en el enlace de navegación de Steam.
        3. Buscar el sorteo solicitado.
        4. Hacer clic en su título.
        5. Capturar pantallas.

    El robot no inicia sesión ni reclama ningún sorteo.
    """

    create_directories()

    filename = create_filename(target_title)

    homepage_screenshot = (
        SCREENSHOT_DIR / "01_homepage.png"
    )

    listing_screenshot = (
        SCREENSHOT_DIR
        / f"02_steam_listing_{filename}.png"
    )

    detail_screenshot = (
        SCREENSHOT_DIR
        / f"03_game_detail_{filename}.png"
    )

    logger.info(
        "Starting browser automation for: %s",
        target_title
    )

    with sync_playwright() as playwright:

        # Inicializar el contexto del navegador y la página
        context = None

        try:

            # 1. Inicializar el navegador Chromium con Playwright
            logger.info("Launching Chromium browser.")

            # Crear un contexto de navegador persistente para mantener el estado entre ejecuciones
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(BROWSER_PROFILE_DIR),
                headless=headless,
                viewport={
                    "width": 1440,
                    "height": 1000
                }
            )

            # Seleccionar la primera página abierta o crear una nueva si no hay ninguna
            page = context.pages[0] if context.pages else context.new_page()

            page.set_default_timeout(
                DEFAULT_TIMEOUT
            )

            # 2. Abrir la página de inicio de GamerPower
            logger.info(
                "Opening GamerPower homepage."
            )

            page.goto(
                HOMEPAGE_URL,
                wait_until="domcontentloaded"
            )

            page.screenshot(
                path=str(homepage_screenshot)
            )

            logger.info(
                "Homepage loaded and screenshot saved."
            )

            # 3. Localizar el enlace de navegación de Steam y hacer clic en él
            logger.info(
                "Locating Steam navigation link."
            )

            steam_link = page.get_by_role(
                "link",
                name="Steam",
                exact=True
            ).first

            steam_link.wait_for(
                state="visible"
            )

            steam_link.click()

            # 4. Esperar a que la página de Steam se cargue y verificar la URL
            page.wait_for_url(
                STEAM_PAGE_PATTERN
            )

            page.wait_for_load_state(
                "domcontentloaded"
            )

            logger.info(
                "Steam giveaway listing opened: %s",
                page.url
            )

            # 5. Buscar el sorteo objetivo en la lista de Steam
            logger.info(
                "Searching for game: %s",
                target_title
            )

            game_link = page.get_by_role(
                "link",
                name=target_title,
                exact=True
            ).first

            game_link.wait_for(
                state="visible"
            )

            game_link.scroll_into_view_if_needed()

            # 6. Guardar la captura de pantalla de la lista de Steam
            page.screenshot(
                path=str(listing_screenshot)
            )

            logger.info(
                "Target game found in Steam listing."
            )

            # 7. Hacer clic en el enlace del sorteo para abrir la página de detalles
            game_link.click()

            page.wait_for_load_state(
                "domcontentloaded"
            )

            heading = page.locator("h1").first

            heading.wait_for(
                state="visible"
            )

            detail_title = heading.inner_text().strip()

            detail_url = page.url

            # 8. Guardar la captura de pantalla de la página de detalles.
            page.screenshot(
                path=str(detail_screenshot),
                full_page=True
            )

            logger.info(
                "Game detail page opened successfully."
            )

            logger.info(
                "Detail page title: %s",
                detail_title
            )

            logger.info(
                "Detail page URL: %s",
                detail_url
            )

            # 9. Devolver los resultados de la ejecución de RPA
            return {
                "target_title": target_title,
                "detail_title": detail_title,
                "detail_url": detail_url,
                "listing_url": HOMEPAGE_URL.rstrip("/")
                    + "/giveaways/steam",
                "homepage_screenshot": str(
                    homepage_screenshot
                ),
                "listing_screenshot": str(
                    listing_screenshot
                ),
                "detail_screenshot": str(
                    detail_screenshot
                ),
                "status": "SUCCESS"
            }

        # Manejo de errores de tiempo de espera de Playwright
        except PlaywrightTimeoutError as error:

            raise RPAError(
                "A browser operation timed out. "
                "Check the website or element locator."
            ) from error

        # Manejo de errores generales de Playwright
        except PlaywrightError as error:

            raise RPAError(
                f"Playwright browser operation failed: {error}"
            ) from error

        # Cierre del contexto del navegador en caso de error o finalización
        finally:

            if context is not None:
                context.close()

                logger.info(
                    "Chromium context closed."
                )


# Main para ejecutar el flujo de trabajo de RPA y guardar los resultados en la base de datos
def main() -> None:
    create_directories()
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                LOG_DIR / "rpa.log",
                encoding="utf-8"
            )
        ]
    )

    print("=" * 65)
    print("              STEAM TRACKER - PLAYWRIGHT RPA")
    print("=" * 65)

    target_title = ""

    try:

        # 1. Recopilar datos de sorteos de Steam desde la API
        print("\n[STEP 1] Collecting Steam giveaway data...")

        giveaways = fetch_giveaways()

        target = next(
            (
                game for game in giveaways
                if game.get("gamerpower_url")
                and "steam" in str(
                    game.get("platforms", "")
                ).casefold()
            ),
            None
        )

        # Si se encontró un sorteo adecuado
        if target is None:

            print("No suitable Steam giveaway was found.")
            return

        target_title = target["title"]

        print(f"Selected game: {target_title}")

        # 2. Ejecutar el flujo de trabajo de RPA con Playwright
        print("\n[STEP 2] Starting Playwright RPA...")

        result = run_rpa_workflow(
            target_title=target_title,
            headless=False
        )


        # 3. Guardar la ejecución de RPA en SQLite
        print("\n[STEP 3] Saving RPA execution to database...")

        run_id = save_rpa_run(result)

        print(f"RPA execution saved. Run ID: {run_id}")

        # Recuperar todas las ejecuciones de RPA almacenadas en la base de datos
        rpa_history = get_all_rpa_runs()

        print(
            "Total RPA executions stored: "
            f"{len(rpa_history)}"
        )


        # 4. Mostrar los resultados de la ejecución de RPA
        print("\n[STEP 4] RPA execution results")
        print("-" * 65)

        print(f"Target game: {result['target_title']}")
        print(f"Detail page title: {result['detail_title']}")
        print(f"Detail page URL: {result['detail_url']}")
        print(f"Status: {result['status']}")

        print("\nScreenshots saved:")

        print(result["homepage_screenshot"])
        print(result["listing_screenshot"])
        print(result["detail_screenshot"])

        print("-" * 65)

        print("\nRPA execution completed successfully.")





    # Manejo de errores de la API de GamerPower
    except GamerPowerAPIError as error:

        logger.error(
            "API collection failed: %s",
            error
        )

        print("\nUnable to retrieve giveaway data.")

    # Manejo de errores de RPA
    except RPAError as error:

        logger.error(
            "RPA execution failed: %s",
            error
        )

        # Si se conoce el título del sorteo objetivo, guardar la ejecución fallida en la base de datos
        if target_title:

            failed_result = {
                "target_title": target_title,
                "status": "FAILED",
                "error_message": str(error)
            }

            # Intentar guardar la ejecución fallida en la base de datos
            try:

                failed_run_id = save_rpa_run(
                    failed_result
                )

                print(
                    "Failed execution saved. "
                    f"Run ID: {failed_run_id}"
                )

            # Manejo de errores de SQLite al guardar la ejecución fallida
            except sqlite3.Error as db_error:

                logger.error(
                    "Could not save failed RPA run: %s",
                    db_error
                )

        print("\nBrowser automation could not be completed.")

    # Manejo de errores de SQLite al guardar la ejecución de RPA
    except sqlite3.Error as error:

        logger.error(
            "Database operation failed: %s",
            error
        )

        print("\nUnable to save RPA execution history.")






# Comando python tracker/rpa_checker.py
if __name__ == "__main__":
    main()
