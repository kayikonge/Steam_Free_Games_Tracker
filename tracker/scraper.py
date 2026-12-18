
"""
Web scraping
"""

import logging
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from tracker.api_client import (
    fetch_giveaways,
    GamerPowerAPIError
)


DEFAULT_TIMEOUT = (5, 20)

ALLOWED_HOSTS = {
    "www.gamerpower.com",
    "gamerpower.com"
}

logger = logging.getLogger(__name__)

# Mensaje de error personalizado para errores de scraping
class ScrapingError(RuntimeError):
    pass

# Función para extraer el contenido de una metaetiqueta específica
def get_meta_content(
    soup: BeautifulSoup,
    selector: str
) -> str:
    # Extraer el contenido de la metaetiqueta especificada por el selector CSS

    element = soup.select_one(selector)

    # Si se encuentra el elemento, devolver su contenido; de lo contrario, devolver una cadena vacía
    if element:
        return str(element.get("content") or "").strip()

    return ""

# Función para extraer párrafos y elementos de lista bajo un encabezado específico
def extract_section_items(
    soup: BeautifulSoup,
    heading_text: str
) -> list[str]:

    target_heading = None

    # Buscar el encabezado objetivo en la página
    for heading in soup.find_all(["h2", "h3"]):

        current_text = heading.get_text(
            " ",
            strip=True
        ).casefold()

        if current_text == heading_text.casefold():

            target_heading = heading
            break

    # Si no se encuentra el encabezado objetivo, devolver una lista vacía
    if target_heading is None:
        return []

    extracted_items = []

    # Iterar sobre los elementos siguientes al encabezado objetivo hasta encontrar otro encabezado
    for element in target_heading.find_all_next(
        ["h2", "h3", "p", "li"]
    ):

        # Si se encuentra otro encabezado, detener la extracción
        if element.name in ["h2", "h3"]:
            break

        text = element.get_text(
            " ",
            strip=True
        )

        if text and text not in extracted_items:
            extracted_items.append(text)

    return extracted_items

# Función principal para raspar la página de giveaway
def scrape_giveaway_page(
    url: str,
    timeout: tuple[float, float] = DEFAULT_TIMEOUT
) -> dict[str, Any]:
    """
    Descarga y extrae información de una página pública de GamerPower.

    Esta función únicamente lee información pública
    no realiza acciones de inicio de sesión ni de reclamación.
    """

    # 1. Validar la URL
    parsed_url = urlparse(url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname not in ALLOWED_HOSTS
    ):
        raise ScrapingError(
            "Only HTTPS pages from GamerPower are allowed."
        )

    # 2. Descargar la página web
    headers = {
        "User-Agent": (
            "SteamFreeGamesTracker/0.1 "
            "(educational scraping project)"
        ),
        "Accept": "text/html",
    }

    try:

        with requests.Session() as session:

            session.headers.update(headers)

            response = session.get(
                url,
                timeout=timeout
            )

            response.raise_for_status()

    except requests.RequestException as error:

        raise ScrapingError(
            f"Could not download the giveaway page: {error}"
        ) from error

    logger.info(
        "Successfully downloaded webpage. HTTP status: %s",
        response.status_code
    )

    # 3. Parsear el contenido HTML con BeautifulSoup
    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    # 4. Extraer el título de la página
    heading = soup.select_one("h1")
    html_title = soup.select_one("title")

    page_title = ""

    if heading:
        page_title = heading.get_text(
            " ",
            strip=True
        )

    elif html_title:
        page_title = html_title.get_text(
            " ",
            strip=True
        )

    # 5. Extraer la sección "About this giveaway"
    about_items = extract_section_items(
        soup,
        "About this giveaway"
    )

    # 6. Extraer la sección "How to claim"
    claim_instructions = extract_section_items(
        soup,
        "How to claim"
    )

    # 7. Extraer la meta descripción de la página
    meta_description = get_meta_content(
        soup,
        'meta[name="description"]'
    )

    if not meta_description:

        meta_description = get_meta_content(
            soup,
            'meta[property="og:description"]'
        )

    # 8. Determinar la descripción principal de la página
    description = ""

    for item in about_items:

        if not item.casefold().startswith("updated "):
            description = item
            break

    if not description:
        description = meta_description

    # 9. Extraer información de actualización si está presente
    updated_info = next(
        (
            item for item in about_items
            if item.casefold().startswith("updated ")
        ),
        ""
    )

    # 10. Combinar el texto relevante de las secciones extraídas
    relevant_text = " ".join(
        about_items + claim_instructions
    )

    if not page_title and not relevant_text and not description:

        raise ScrapingError(
            "The webpage was downloaded, but no useful "
            "giveaway information was found."
        )

    logger.info(
        "Extracted About and How to claim sections."
    )

    # 11. Devolver los datos extraídos en un diccionario
    return {
        "url": url,
        "title": page_title,
        "description": description,
        "meta_description": meta_description,
        "about_items": about_items,
        "claim_instructions": claim_instructions,
        "updated_info": updated_info,
        "relevant_text": relevant_text,
        "http_status": response.status_code,
    }

# Función principal para ejecutar el script de scraping
def main() -> None:

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )
    )

    print("=" * 60)
    print("          STEAM GIVEAWAY WEB SCRAPER")
    print("=" * 60)

    try:

        # 1. Giveaway para obtener registros de la API
        print("\n[STEP 1] Collecting giveaway records...")

        raw_giveaways = fetch_giveaways()

        print(f"Records collected: {len(raw_giveaways)}")

        if not raw_giveaways:
            print("No active giveaway records available.")
            return

        # 2. Encontrar un giveaway con una URL de detalle
        print("\n[STEP 2] Finding a giveaway detail page...")

        target = next(
            (
                game for game in raw_giveaways
                if game.get("gamerpower_url")
            ),
            None
        )

        # Si no se encuentra un giveaway con una URL de detalle, mostrar un mensaje de error
        if target is None:

            available_fields = ", ".join(
                sorted(raw_giveaways[0].keys())
            )

            raise ScrapingError(
                "No gamerpower_url was found. "
                f"Available fields: {available_fields}"
            )

        detail_url = target["gamerpower_url"]

        print(
            f"Selected game: "
            f"{target.get('title', 'Unknown')}"
        )

        print(f"Detail page: {detail_url}")

        # 3. Scraping el contenido de la página de giveaway
        print("\n[STEP 3] Scraping the webpage...")

        scraped_data = scrape_giveaway_page(
            detail_url
        )

        # 4. Mostrar los resultados del scraping
        print("\n[STEP 4] Targeted scraping results")
        print("-" * 60)

        print(
            f"HTTP status: "
            f"{scraped_data['http_status']}"
        )

        print(
            f"Page title: "
            f"{scraped_data['title']}"
        )

        print(
            f"Description: "
            f"{scraped_data['description'] or 'Not found'}"
        )

        print(
            f"Page update: "
            f"{scraped_data['updated_info'] or 'Not found'}"
        )

        print("\nAbout this giveaway:")

        # Mostrar los elementos de la sección "About this giveaway"
        if scraped_data["about_items"]:

            for item in scraped_data["about_items"]:
                print(f"- {item}")

        else:
            print("Section not found.")

        print("\nHow to claim:")

        # Mostrar los elementos de la sección "How to claim"
        if scraped_data["claim_instructions"]:

            for number, instruction in enumerate(
                scraped_data["claim_instructions"],
                start=1
            ):
                print(f"{number}. {instruction}")

        else:
            print("Claim instructions not found.")

        print("-" * 60)

        print("\nTargeted web scraping completed.")

    # Manejo de errores durante la recolección de registros y el scraping
    except GamerPowerAPIError as error:

        logger.error(
            "API collection failed: %s",
            error
        )

        print("\nUnable to collect giveaway records.")

    # Manejo de errores durante el scraping de la página de giveaway
    except ScrapingError as error:

        logger.error(
            "Scraping failed: %s",
            error
        )

        print("\nUnable to scrape the giveaway page.")

# python -m tracker.scraper 
if __name__ == "__main__":
    main()
