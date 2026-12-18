
"""
Data normalization, classification and deduplication.
"""

from typing import Any

# Función para convertir un valor de la API en texto limpio
def to_text(value: Any) -> str:
    # None , vacio
    if value is None:
        return ""
    # Si es una lista, se unen los elementos con comas
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)

    return str(value).strip()

# Función para clasificar la oferta según el texto
def classify_offer(record: dict[str, Any]) -> str:
    # Convierte los campos relevantes a texto y los combina en un solo string
    title = to_text(record.get("title"))
    description = to_text(record.get("description"))
    instructions = to_text(record.get("instructions"))

    text = f"{title} {description} {instructions}".casefold()
    text = text.replace("–", "-").replace("—", "-")

    
    if "free weekend" in text:
        return "FREE_WEEKEND"

    if "free to keep" in text or "free-to-keep" in text:
        return "FREE_TO_KEEP"

    if (
        "keep forever" in text
        or "keep it forever" in text
        or "permanent ownership" in text
    ):
        return "FREE_TO_KEEP"

    if "free to play" in text or "free-to-play" in text:
        return "FREE_TO_PLAY"

    if (
        "steam" in text
        and (
            "steam key" in text
            or "steam keys" in text
            or "key giveaway" in text
        )
    ):
        return "STEAM_KEY_GIVEAWAY"

    return "UNKNOWN"

# Función para generar una clave de deduplicación estable para identificar registros duplicados
def get_deduplication_key(record: dict[str, Any]) -> str:

    record_id = to_text(record.get("id"))
    # Si el registro tiene un ID, se utiliza como clave de deduplicación
    if record_id:
        return f"id:{record_id}"
    
    # Si no hay ID, se utiliza la URL de la página de reclamo o el título como clave
    url = to_text(
        record.get("open_giveaway_url")
        or record.get("gamerpower_url")
    )

    # Si la URL es válida y no es "n/a", se utiliza como clave de deduplicación
    if url and url.casefold() != "n/a":
        return f"url:{url.rstrip('/').casefold()}"

    # Si no hay URL válida, se utiliza el título como clave de deduplicación
    title = to_text(record.get("title"))
    return f"title:{title.casefold()}"

# Función para procesar los registros de giveaways, eliminando duplicados y clasificando cada registro
def process_giveaways(
    raw_giveaways: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    

    processed = []
    seen = set()

    
    for record in raw_giveaways:

        
        if not isinstance(record, dict):
            continue

        title = to_text(record.get("title"))

        if not title:
            continue

        # Se genera una clave de deduplicación para el registro actual
        unique_key = get_deduplication_key(record)

        if unique_key in seen:
            continue

        seen.add(unique_key)

        platforms = to_text(record.get("platforms"))

        is_steam = "steam" in (
            platforms + " " + title
        ).casefold()

        # Se construye un diccionario con los campos relevantes del registro, incluyendo la categoría de la oferta
        item = {
            "id": to_text(record.get("id")),
            "title": title,
            "worth": to_text(record.get("worth")) or "N/A",
            "platforms": platforms or "Unknown",
            "api_type": to_text(record.get("type")) or "Unknown",
            "end_date": to_text(record.get("end_date")) or "N/A",
            "url": to_text(
                record.get("open_giveaway_url")
                or record.get("gamerpower_url")
            ) or "N/A",
            "is_steam": is_steam,
            "offer_category": classify_offer(record),
        }

        processed.append(item)

    return processed

# Función principal para pruebas manuales
def main() -> None:
    """Run a local test without making an API request."""

    sample_data = [
        {
            "id": 1,
            "title": "Call of Juarez: Gunslinger (Steam) Giveaway",
            "worth": "$14.99",
            "platforms": "PC, Steam",
            "type": "Game",
            "end_date": "2026-12-11 23:59:00",
            "open_giveaway_url": "https://example.com/game1",
        },
        {
            "id": 2,
            "title": "Dwarven Realms (Steam) Key Giveaway",
            "worth": "$9.99",
            "platforms": "PC, Steam",
            "type": "Game",
            "end_date": "N/A",
            "open_giveaway_url": "https://example.com/game2",
        },
        {
            "id": 3,
            "title": "Example Free to Keep Game",
            "platforms": "Steam",
            "description": "This game is free to keep forever.",
        },
        {
            "id": 4,
            "title": "Example Free Weekend Game",
            "platforms": "Steam",
            "description": "Play this game during the free weekend.",
        },
        {
            "id": 2,
            "title": "Dwarven Realms (Steam) Key Giveaway",
            "platforms": "PC, Steam",
            "open_giveaway_url": "https://example.com/game2",
        },
    ]

    results = process_giveaways(sample_data)

    print("=" * 55)
    print("       STEAM GIVEAWAY DATA PROCESSOR")
    print("=" * 55)

    print(f"\nInput records: {len(sample_data)}")
    print(f"Processed records: {len(results)}")
    print(f"Duplicates removed: {len(sample_data) - len(results)}")

    for number, item in enumerate(results, start=1):
        print(f"\nGame {number}: {item['title']}")
        print(f"Category: {item['offer_category']}")
        print(f"Steam platform: {item['is_steam']}")
        print(f"Estimated value: {item['worth']}")

    print("\nData processing completed.")

# Punto de entrada del script, terminal comando: python tracker/processor.py
if __name__ == "__main__":
    main()
