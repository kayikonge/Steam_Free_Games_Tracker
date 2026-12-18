
"""
Compare API
"""

import re
from difflib import SequenceMatcher
from typing import Any

#Funcion para normalizar el título de un juego, eliminando puntuación y normalizando espacios en blanco.
def normalize_title(title: str) -> str:

    text = str(title or "").casefold()

    # Eliminar puntuación y normalizar espacios en blanco.
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()

#Funcion para comparar títulos de juegos entre la API y la página web, devolviendo un valor de similitud entre 0 y 1.
def compare_titles(
    api_title: str,
    scraped_title: str
) -> float:
    # Normalizar los títulos antes de compararlos.
    first = normalize_title(api_title)
    second = normalize_title(scraped_title)

    if not first or not second:
        return 0.0

    return SequenceMatcher(
        None,
        first,
        second
    ).ratio()

# Funcion para reconciliar la información de un sorteo entre la API y la página web, devolviendo un diccionario con el estado de la comparación.
def reconcile_giveaway(
    api_record: dict[str, Any],
    scraped_data: dict[str, Any]
) -> dict[str, Any]:
    """
    Compara la información obtenida de la API y de la página web extraída.

    Esta comparación verifica la coherencia de los títulos y si existen
    descripciones e instrucciones de reclamo útiles.

    No demuestra que un sorteo sea legítimo ni que un juego pueda
    conservarse de forma permanente.
    """

    api_title = str(
        api_record.get("title") or ""
    ).strip()

    scraped_title = str(
        scraped_data.get("title") or ""
    ).strip()

    similarity = compare_titles(
        api_title,
        scraped_title
    )

    # Determinar el estado de la comparación de títulos.
    if not api_title or not scraped_title:

        title_status = "MISSING"

    elif similarity >= 0.85:

        title_status = "MATCH"

    elif similarity >= 0.65:

        title_status = "REVIEW"

    else:

        title_status = "MISMATCH"

    # Verificar la disponibilidad de descripción e instrucciones de reclamo.
    description = str(
        scraped_data.get("description") or ""
    ).strip()

    claim_instructions = scraped_data.get(
        "claim_instructions",
        []
    )

    has_description = bool(description)

    has_claim_instructions = (
        isinstance(claim_instructions, list)
        and len(claim_instructions) > 0
    )

    # Determinar el estado general de la reconciliación.
    if title_status == "MISMATCH":

        overall_status = "MISMATCH"

    elif title_status == "REVIEW":

        overall_status = "REVIEW"

    elif title_status == "MISSING":

        overall_status = "INSUFFICIENT_DATA"

    elif has_description and has_claim_instructions:

        overall_status = "CONSISTENT"

    else:

        overall_status = "PARTIAL"

    return {
        "api_title": api_title,
        "scraped_title": scraped_title,
        "title_similarity": round(similarity, 3),
        "title_status": title_status,
        "has_description": has_description,
        "has_claim_instructions": has_claim_instructions,
        "reconciliation_status": overall_status,
    }

# Main funcion para ejecutar pruebas de reconciliación de sorteos entre la API y la página web.
def main() -> None:

    print("=" * 60)
    print("       STEAM GIVEAWAY RECONCILIATION")
    print("=" * 60)

    # 1. Prueba de reconciliación con títulos coincidentes y datos completos.
    api_record = {
        "title": (
            "Call of Juarez: Gunslinger "
            "(Steam) Giveaway"
        )
    }

    scraped_data = {
        "title": (
            "Call of Juarez: Gunslinger "
            "(Steam) Giveaway"
        ),
        "description": (
            "Grab Call of Juarez: Gunslinger "
            "for free on Steam!"
        ),
        "claim_instructions": [
            "Click the button to visit the giveaway page.",
            "Download directly via Steam before 11 Dec."
        ]
    }

    print("\n[TEST 1] Matching information")

    result = reconcile_giveaway(
        api_record,
        scraped_data
    )

    print(f"API title: {result['api_title']}")
    print(f"Webpage title: {result['scraped_title']}")
    print(
        "Title similarity: "
        f"{result['title_similarity']}"
    )
    print(f"Title status: {result['title_status']}")
    print(
        "Description available: "
        f"{result['has_description']}"
    )
    print(
        "Claim instructions available: "
        f"{result['has_claim_instructions']}"
    )
    print(
        "Overall result: "
        f"{result['reconciliation_status']}"
    )

    # 2. Prueba de reconciliación con títulos diferentes y datos incompletos.
    different_api_record = {
        "title": "Call of Juarez: Gunslinger"
    }

    different_scraped_data = {
        "title": "Different Example Game",
        "description": "Example description",
        "claim_instructions": ["Example instruction"]
    }
    
    print("\n[TEST 2] Different titles")

    result = reconcile_giveaway(
        different_api_record,
        different_scraped_data
    )

    print(f"Title status: {result['title_status']}")
    print(
        "Overall result: "
        f"{result['reconciliation_status']}"
    )

    print("\nReconciliation tests completed.")

#Comando python tracker/reconciler.py para ejecutar
if __name__ == "__main__":
    main()
