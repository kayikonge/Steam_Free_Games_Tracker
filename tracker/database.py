
"""
SQLite
"""

import json
import sqlite3
from pathlib import Path
from typing import Any

# Path de SQLite
DEFAULT_DB_PATH = Path("data") / "steam_tracker.db"

# Función interna para abrir una conexión a la base de datos
def _connect(db_path: str | Path) -> sqlite3.Connection:

    path = Path(db_path)

    # Crear el directorio padre si no existe
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(path))

    # Permite acceder a las columnas por nombre: row["title"]
    connection.row_factory = sqlite3.Row

    return connection

# Función para crear las tablas necesarias si no existen
def initialize_database(
    db_path: str | Path = DEFAULT_DB_PATH
) -> None:

    connection = _connect(db_path)

    try:

        # 1. información original de los giveaways de la API.
        # PENDING = pendiente de enviar
        # SENT = ya notificado
        # SKIPPED = omitido
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS giveaways (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_key TEXT NOT NULL UNIQUE,
                source_id TEXT,
                title TEXT NOT NULL,
                worth TEXT NOT NULL,
                platforms TEXT NOT NULL,
                api_type TEXT NOT NULL,
                end_date TEXT NOT NULL,
                url TEXT NOT NULL,
                is_steam INTEGER NOT NULL
                    CHECK (is_steam IN (0, 1)),
                offer_category TEXT NOT NULL,
                first_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                notification_status TEXT NOT NULL DEFAULT 'PENDING'
            )
            """
        )

        # 2. resultados del scraping y de la validación.
        # about_items y claim_instructions se guardan como JSON.
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS validation_results (
                validation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_key TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                scraped_title TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                meta_description TEXT NOT NULL DEFAULT '',
                about_items TEXT NOT NULL DEFAULT '[]',
                claim_instructions TEXT NOT NULL DEFAULT '[]',
                http_status INTEGER,
                title_similarity REAL,
                title_status TEXT NOT NULL DEFAULT 'UNKNOWN',
                has_description INTEGER NOT NULL DEFAULT 0,
                has_claim_instructions INTEGER NOT NULL DEFAULT 0,
                reconciliation_status TEXT NOT NULL,
                last_checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # 3. historial de ejecuciones del navegador (RPA).
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS rpa_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_title TEXT NOT NULL,
                detail_title TEXT NOT NULL DEFAULT '',
                detail_url TEXT NOT NULL DEFAULT '',
                listing_url TEXT NOT NULL DEFAULT '',
                homepage_screenshot TEXT NOT NULL DEFAULT '',
                listing_screenshot TEXT NOT NULL DEFAULT '',
                detail_screenshot TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                error_message TEXT NOT NULL DEFAULT '',
                executed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        

        )





        # Migración: añadir notification_status a bases de datos antiguas.
        # Las filas existentes se marcan como SKIPPED para no notificarlas de nuevo.
        columns = connection.execute(
            "PRAGMA table_info(giveaways)"
        ).fetchall()

        column_names = {
            column["name"] for column in columns
        }

        if "notification_status" not in column_names:

            connection.execute(
                """
                ALTER TABLE giveaways
                ADD COLUMN notification_status
                TEXT NOT NULL DEFAULT 'SKIPPED'
                """
            )


        connection.commit()

    finally:
        connection.close()


# Función para generar un identificador estable de un giveaway.
# Orden de prioridad: id -> url -> title.
def _get_external_key(game: dict[str, Any]) -> str:

    source_id = str(game.get("id") or "").strip()

    if source_id and source_id.casefold() != "n/a":
        return f"id:{source_id}"

    url = str(game.get("url") or "").strip()

    if url and url.casefold() != "n/a":
        return f"url:{url.rstrip('/').casefold()}"

    title = str(game.get("title") or "").strip()

    return f"title:{title.casefold()}"

# Función para guardar giveaways procesados: inserta nuevos y actualiza existentes.
# Devuelve (inserted_count, updated_count).
def save_giveaways(
    giveaways: list[dict[str, Any]],
    db_path: str | Path = DEFAULT_DB_PATH
) -> tuple[int, int]:

    initialize_database(db_path)

    connection = _connect(db_path)

    inserted_count = 0
    updated_count = 0

    try:

        for game in giveaways:

            # Ignorar elementos que no sean diccionarios
            if not isinstance(game, dict):
                continue

            title = str(game.get("title") or "").strip()

            # Ignorar registros sin título
            if not title:
                continue

            external_key = _get_external_key(game)

            source_id = str(game.get("id") or "").strip() or None
            worth = str(game.get("worth") or "N/A")
            platforms = str(game.get("platforms") or "Unknown")
            api_type = str(game.get("api_type") or "Unknown")
            end_date = str(game.get("end_date") or "N/A")
            url = str(game.get("url") or "N/A")

            is_steam = 1 if game.get("is_steam") else 0

            offer_category = str(
                game.get("offer_category") or "UNKNOWN"
            )

            # Comprobar si el giveaway ya existe
            existing = connection.execute(
                """
                SELECT record_id
                FROM giveaways
                WHERE external_key = ?
                """,
                (external_key,)
            ).fetchone()

            if existing:

                # Actualizar solo campos de datos.
                # notification_status no se toca para no reenviar notificaciones.
                connection.execute(
                    """
                    UPDATE giveaways
                    SET source_id = ?,
                        title = ?,
                        worth = ?,
                        platforms = ?,
                        api_type = ?,
                        end_date = ?,
                        url = ?,
                        is_steam = ?,
                        offer_category = ?,
                        last_seen_at = CURRENT_TIMESTAMP
                    WHERE external_key = ?
                    """,
                    (
                        source_id,
                        title,
                        worth,
                        platforms,
                        api_type,
                        end_date,
                        url,
                        is_steam,
                        offer_category,
                        external_key
                    )
                )

                updated_count += 1

            else:

                # Insertar nuevo giveaway con notification_status = 'PENDING'
                connection.execute(
                    """
                    INSERT INTO giveaways (
                        external_key,
                        source_id,
                        title,
                        worth,
                        platforms,
                        api_type,
                        end_date,
                        url,
                        is_steam,
                        offer_category,
                        notification_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
                    """,
                    (
                        external_key,
                        source_id,
                        title,
                        worth,
                        platforms,
                        api_type,
                        end_date,
                        url,
                        is_steam,
                        offer_category
                    )
                )

                inserted_count += 1

        connection.commit()

    # Si falla alguna operación, deshacer todos los cambios del lote
    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()

    return inserted_count, updated_count

# Función para obtener todos los giveaways guardados
def get_all_giveaways(
    db_path: str | Path = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:

    initialize_database(db_path)

    connection = _connect(db_path)

    # Recuperar todos los registros de la tabla giveaways, ordenados por fecha de primer registro y título
    try:

        rows = connection.execute(
            """
            SELECT *
            FROM giveaways
            ORDER BY first_seen_at DESC, title COLLATE NOCASE ASC
            """
        ).fetchall()

        results = []

        # Convertir is_steam de entero (0/1) a booleano
        for row in rows:
            game = dict(row)
            game["is_steam"] = bool(game["is_steam"])
            results.append(game)

        return results

    finally:
        connection.close()

# Función para guardar resultados de scraping y validación.
# Devuelve (inserted_count, updated_count).
def save_validation_results(
    results: list[dict[str, Any]],
    db_path: str | Path = DEFAULT_DB_PATH
) -> tuple[int, int]:

    initialize_database(db_path)

    connection = _connect(db_path)

    inserted_count = 0
    updated_count = 0

    # Guardar cada resultado de validación en la base de datos
    try:

        for result in results:

            if not isinstance(result, dict):
                continue

            title = str(result.get("title") or "").strip()

            if not title:
                continue

            external_key = _get_external_key(result)

            # Extraer detalles y datos de scraping del resultado
            details = result.get("details") or {}
            scraped = result.get("scraped_data") or {}

            scraped_title = str(
                scraped.get("title") or ""
            )

            description = str(
                scraped.get("description") or ""
            )

            meta_description = str(
                scraped.get("meta_description") or ""
            )

            # Serializar listas a JSON para guardarlas como texto
            about_items = json.dumps(
                scraped.get("about_items", []),
                ensure_ascii=False
            )

            claim_instructions = json.dumps(
                scraped.get("claim_instructions", []),
                ensure_ascii=False
            )

            http_status = scraped.get("http_status")

            title_similarity = details.get(
                "title_similarity"
            )

            title_status = str(
                details.get("title_status") or "UNKNOWN"
            )
            
            # Convertir booleanos a enteros (0/1) para SQLite
            has_description = 1 if details.get(
                "has_description"
            ) else 0

            has_claim_instructions = 1 if details.get(
                "has_claim_instructions"
            ) else 0

            reconciliation_status = str(
                result.get("status") or "UNKNOWN"
            )

            # Comprobar si ya existe un registro de validación para este giveaway
            existing = connection.execute(
                """
                SELECT validation_id
                FROM validation_results
                WHERE external_key = ?
                """,
                (external_key,)
            ).fetchone()

            # Preparar los valores para la inserción o actualización
            values = (
                title,
                scraped_title,
                description,
                meta_description,
                about_items,
                claim_instructions,
                http_status,
                title_similarity,
                title_status,
                has_description,
                has_claim_instructions,
                reconciliation_status
            )

            # Si el registro ya existe, actualizarlo; si no, insertarlo
            if existing:

                connection.execute(
                    """
                    UPDATE validation_results
                    SET title = ?,
                        scraped_title = ?,
                        description = ?,
                        meta_description = ?,
                        about_items = ?,
                        claim_instructions = ?,
                        http_status = ?,
                        title_similarity = ?,
                        title_status = ?,
                        has_description = ?,
                        has_claim_instructions = ?,
                        reconciliation_status = ?,
                        last_checked_at = CURRENT_TIMESTAMP
                    WHERE external_key = ?
                    """,
                    values + (external_key,)
                )

                updated_count += 1

            # Si no existe, insertar un nuevo registro
            else:

                connection.execute(
                    """
                    INSERT INTO validation_results (
                        external_key,
                        title,
                        scraped_title,
                        description,
                        meta_description,
                        about_items,
                        claim_instructions,
                        http_status,
                        title_similarity,
                        title_status,
                        has_description,
                        has_claim_instructions,
                        reconciliation_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (external_key,) + values
                )

                inserted_count += 1

        connection.commit()

    # Si falla alguna operación, deshacer todos los cambios del lote
    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()

    return inserted_count, updated_count

# Función para obtener todos los resultados de validación guardados
def get_all_validation_results(
    db_path: str | Path = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:

    initialize_database(db_path)

    connection = _connect(db_path)

    try:

        rows = connection.execute(
            """
            SELECT *
            FROM validation_results
            ORDER BY last_checked_at DESC, title COLLATE NOCASE ASC
            """
        ).fetchall()

        results = []

        for row in rows:

            item = dict(row)

            # Convertir enteros (0/1) a booleanos
            item["has_description"] = bool(
                item["has_description"]
            )

            item["has_claim_instructions"] = bool(
                item["has_claim_instructions"]
            )

            # Deserializar JSON a listas de Python
            item["about_items"] = json.loads(
                item["about_items"]
            )

            item["claim_instructions"] = json.loads(
                item["claim_instructions"]
            )

            results.append(item)

        return results

    finally:
        connection.close()


# Función para guardar una ejecución de RPA y devolver su run_id
def save_rpa_run(
    result: dict[str, Any],
    db_path: str | Path = DEFAULT_DB_PATH
) -> int:

    initialize_database(db_path)

    target_title = str(
        result.get("target_title") or ""
    ).strip()

    status = str(
        result.get("status") or "UNKNOWN"
    )

    # El título objetivo es obligatorio
    if not target_title:
        raise ValueError("RPA target title cannot be empty.")

    connection = _connect(db_path)

    try:

        # Los campos ausentes se guardan como cadena vacía
        cursor = connection.execute(
            """
            INSERT INTO rpa_runs (
                target_title,
                detail_title,
                detail_url,
                listing_url,
                homepage_screenshot,
                listing_screenshot,
                detail_screenshot,
                status,
                error_message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                target_title,
                str(result.get("detail_title") or ""),
                str(result.get("detail_url") or ""),
                str(result.get("listing_url") or ""),
                str(result.get("homepage_screenshot") or ""),
                str(result.get("listing_screenshot") or ""),
                str(result.get("detail_screenshot") or ""),
                status,
                str(result.get("error_message") or "")
            )
        )

        connection.commit()

        # lastrowid es el run_id autogenerado
        return int(cursor.lastrowid)

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()

# Función para obtener el historial completo de ejecuciones RPA
def get_all_rpa_runs(
    db_path: str | Path = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:

    initialize_database(db_path)

    connection = _connect(db_path)

    try:

        rows = connection.execute(
            """
            SELECT *
            FROM rpa_runs
            ORDER BY run_id DESC
            """
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:
        connection.close()






# Función para obtener los giveaways de Steam pendientes de notificar.
# Solo devuelve registros con is_steam = 1 y notification_status = 'PENDING'.
def get_pending_telegram_notifications(
    db_path: str | Path = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:

    initialize_database(db_path)

    connection = _connect(db_path)

    try:

        rows = connection.execute(
            """
            SELECT external_key, title, worth,
                   end_date, url, offer_category
            FROM giveaways
            WHERE is_steam = 1
              AND notification_status = 'PENDING'
            ORDER BY first_seen_at ASC
            """
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:
        connection.close()

# Función para marcar como 'SENT' los giveaways ya notificados.
# Solo actualiza filas que aún están en 'PENDING' (operación idempotente).
def mark_telegram_notifications_sent(
    external_keys: list[str],
    db_path: str | Path = DEFAULT_DB_PATH
) -> int:

    # Sin claves no hay nada que actualizar
    if not external_keys:
        return 0

    initialize_database(db_path)

    connection = _connect(db_path)

    try:

        cursor = connection.executemany(
            """
            UPDATE giveaways
            SET notification_status = 'SENT'
            WHERE external_key = ?
              AND notification_status = 'PENDING'
            """,
            [(key,) for key in external_keys]
        )

        connection.commit()

        # rowcount indica cuántas filas cambiaron realmente
        return cursor.rowcount

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()







# Función principal: inicializa la base de datos y muestra su estado actual
def main() -> None:

    initialize_database()

    saved_giveaways = get_all_giveaways()
    saved_validations = get_all_validation_results()
    saved_rpa_runs = get_all_rpa_runs()
    pending_notifications = get_pending_telegram_notifications()

    print("=" * 55)
    print("       STEAM TRACKER DATABASE")
    print("=" * 55)

    print("\nDatabase initialized successfully.")
    print(f"Database file: {DEFAULT_DB_PATH}")

    print("\nTable 1: giveaways")
    print(f"Saved giveaway records: {len(saved_giveaways)}")

    print("\nTable 2: validation_results")
    print(f"Saved validation records: {len(saved_validations)}")

    print("\nTable 3: rpa_runs")
    print(f"Saved RPA execution records: {len(saved_rpa_runs)}")

    print("\nTelegram notifications")
    print(
        f"Pending notifications: "
        f"{len(pending_notifications)}"
    )
    
    print("\nDatabase initialization completed.")

# python -m tracker.database
if __name__ == "__main__":
    main()
