"""
Programa principal del Steam Free Games Tracker.
Coordina todo el flujo del robot: API, procesamiento, base de datos,
scraping, reconciliación, notificaciones, RPA y analítica.
"""

import logging
import sqlite3
from collections import Counter
from tracker.analytics import generate_analytics
from tracker.api_client import (
    fetch_giveaways,
    GamerPowerAPIError
)

from tracker.processor import process_giveaways

from tracker.database import (
    save_giveaways,
    get_all_giveaways,
    save_validation_results,
    get_all_validation_results,
    save_rpa_run,
    get_all_rpa_runs,
    get_pending_telegram_notifications,
    mark_telegram_notifications_sent
)

from tracker.scraper import (
    scrape_giveaway_page,
    ScrapingError
)

from tracker.reconciler import reconcile_giveaway

from tracker.rpa_checker import (
    run_rpa_workflow,
    RPAError
)

from tracker.notifier import (
    send_telegram_message,
    TelegramBotError
)

# Función para encontrar el registro original de la API que corresponde a un giveaway ya procesado. Busca primero por id y, si no lo encuentra, por título.
def find_raw_record(processed_game, raw_giveaways):

    game_id = str(processed_game.get("id") or "").strip()

    # Búsqueda por id (si existe y no es "N/A").
    if game_id and game_id.casefold() != "n/a":

        for raw_game in raw_giveaways:

            raw_id = str(raw_game.get("id") or "").strip()

            if raw_id == game_id:
                return raw_game
            
    # Búsqueda alternativa por título en minúsculas.
    game_title = str(
        processed_game.get("title") or ""
    ).strip().casefold()

    for raw_game in raw_giveaways:

        raw_title = str(
            raw_game.get("title") or ""
        ).strip().casefold()

        if raw_title == game_title:
            return raw_game
        
    # No se encontró coincidencia.
    return None

# Función principal del robot.
# Ejecuta el flujo completo y captura los errores globales.
def main():

    # Configurar el logging para mostrar mensajes en consola.
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )
    )

    print("=" * 65)
    print("                STEAM FREE GAMES TRACKER")
    print("=" * 65)

    try:



        # 1. Obtener los datos de la API.
        print("\n[STEP 1] Collecting giveaway data...")

        raw_giveaways = fetch_giveaways()

        print(f"Raw records collected: {len(raw_giveaways)}")






        # 2. Normalizar, clasificar y eliminar duplicados.
        print("\n[STEP 2] Processing giveaway data...")

        processed_giveaways = process_giveaways(
            raw_giveaways
        )

        # Filtrar solo los giveaways de Steam.
        steam_giveaways = [
            game for game in processed_giveaways
            if game["is_steam"]
        ]

        print(f"Processed records: {len(processed_giveaways)}")
        print(f"Steam records: {len(steam_giveaways)}")

        print(
            "Duplicates or invalid records removed: "
            f"{len(raw_giveaways) - len(processed_giveaways)}"
        )







        # 3. Guardar los datos de la API en SQLite.
        print("\n[STEP 3] Saving data to SQLite...")

        inserted_count, updated_count = save_giveaways(
            steam_giveaways
        )

        print(f"New records inserted: {inserted_count}")
        print(f"Existing records updated: {updated_count}")









        # 4. Scraping y reconciliación de cada página de detalle.
        print("\n[STEP 4] Scraping and validating webpages...")
        print("-" * 65)

        reconciliation_results = []

        for game in steam_giveaways:

            print(f"\nGame: {game['title']}")

            # Buscar el registro original de la API para este juego.
            raw_game = find_raw_record(
                game,
                raw_giveaways
            )

            # Mantener el mismo identificador que usa la tabla giveaways.
            validation_record = {
                "id": game.get("id"),
                "url": game.get("url"),
                "title": game["title"]
            }

            # Si no se encuentra el registro original, no se puede validar.
            if raw_game is None:

                print("Status: ORIGINAL API RECORD NOT FOUND")

                reconciliation_results.append({
                    **validation_record,
                    "status": "INSUFFICIENT_DATA"
                })

                continue

            # Se necesita la URL de la página de detalle para hacer scraping.
            detail_url = raw_game.get("gamerpower_url")

            if not detail_url:

                print("Status: DETAIL PAGE URL NOT AVAILABLE")

                reconciliation_results.append({
                    **validation_record,
                    "status": "NO_DETAIL_URL"
                })

                continue

            print(f"Detail page: {detail_url}")

            try:

                # Descargar y extraer la información de la página.
                scraped_data = scrape_giveaway_page(
                    detail_url
                )

                # Comparar la información de la API con la de la página.
                validation = reconcile_giveaway(
                    raw_game,
                    scraped_data
                )

                # Guardar el resultado completo para paso 5.
                reconciliation_results.append({
                    **validation_record,
                    "status": validation[
                        "reconciliation_status"
                    ],
                    "details": validation,
                    "scraped_data": scraped_data
                })

                # Mostrar los resultados de la validación por pantalla.
                print(
                    "Webpage title: "
                    f"{validation['scraped_title']}"
                )

                print(
                    "Title similarity: "
                    f"{validation['title_similarity']}"
                )

                print(
                    "Title status: "
                    f"{validation['title_status']}"
                )

                print(
                    "Description available: "
                    f"{validation['has_description']}"
                )

                print(
                    "Claim instructions available: "
                    f"{validation['has_claim_instructions']}"
                )

                print(
                    "Reconciliation result: "
                    f"{validation['reconciliation_status']}"
                )

            except ScrapingError as error:

                # Si el scraping falla, registrar el error y continuar.
                logging.warning(
                    "Could not scrape %s: %s",
                    game["title"],
                    error
                )

                reconciliation_results.append({
                    **validation_record,
                    "status": "SCRAPING_FAILED"
                })

                print("Scraping status: FAILED")

        # 5. Guardar los resultados de validación en SQLite.
        print("\n[STEP 5] Saving validation results...")

        validation_inserted, validation_updated = (
            save_validation_results(reconciliation_results)
        )

        print(
            f"New validation records inserted: "
            f"{validation_inserted}"
        )

        print(
            f"Existing validation records updated: "
            f"{validation_updated}"
        )







        # 6. Leer de nuevo la base de datos para comprobar el estado.
        print("\n[STEP 6] Reading database records...")

        stored_giveaways = get_all_giveaways()

        stored_steam_giveaways = [
            game for game in stored_giveaways
            if game["is_steam"]
        ]

        stored_validations = get_all_validation_results()

        print(
            "Total Steam records stored: "
            f"{len(stored_steam_giveaways)}"
        )

        print(
            "Total validation records stored: "
            f"{len(stored_validations)}"
        )
        print("\n--- Stored Steam Giveaways List ---")
        for idx, game in enumerate(stored_steam_giveaways, start=1):
            print(
                f"{idx:02d}. [{game['notification_status']}] "
                f"{game['title']} | Worth: {game['worth']} | "
                f"Category: {game['offer_category']}"
            )
            print(f"    URL: {game['url']}")
        print("-" * 35)







        # 7. Estadísticas por categoría de oferta.
        print("\n[STEP 7] Category statistics (this run)")

        category_counts = Counter(
            game["offer_category"]
            for game in steam_giveaways
        )

        for category, count in category_counts.items():
            print(f"{category}: {count}")






        # 8. Estadísticas de reconciliación.
        print("\n[STEP 8] Reconciliation statistics")

        validation_counts = Counter(
            result["status"]
            for result in reconciliation_results
        )

        if validation_counts:

            for status, count in validation_counts.items():
                print(f"{status}: {count}")

        else:

            print("No reconciliation results available.")





        




        
        # 9. Enviar notificaciones de Telegram para nuevos giveaways.
        print("\n[STEP 9] Checking Telegram notifications...")
        print("-" * 65)

        pending_notifications = (
            get_pending_telegram_notifications()
        )

        print(
            f"Pending notifications: "
            f"{len(pending_notifications)}"
        )

        if not pending_notifications:

            print("No new giveaways to notify.")

        else:

            for game in pending_notifications:

                # Construir el mensaje con los datos del giveaway.
                message = (
                    "🎮 Steam Free Games Tracker\n\n"
                    "A new Steam giveaway has been discovered!\n\n"
                    f"Game: {game['title']}\n"
                    f"Category: {game['offer_category']}\n"
                    f"Estimated value: {game['worth']}\n"
                    f"End date: {game['end_date']}\n"
                    f"Giveaway page: {game['url']}"
                )

                try:

                    # Enviar la notificación por Telegram.
                    sent_message = send_telegram_message(
                        message
                    )

                    # Marcar como SENT solo si Telegram confirmó el envío.
                    updated_count = (
                        mark_telegram_notifications_sent(
                            [game["external_key"]]
                        )
                    )

                    if updated_count == 1:

                        print(
                            "Notification sent successfully: "
                            f"{game['title']}"
                        )

                        print(
                            "Telegram Message ID: "
                            f"{sent_message['message_id']}"
                        )

                    else:

                        # El mensaje se envió, pero el estado no se actualizó.
                        logging.error(
                            "Message was sent, but notification "
                            "status was not updated: %s",
                            game["title"]
                        )

                except TelegramBotError as error:

                    # Si falla el envío, el registro queda en PENDING y se reintentará en la siguiente ejecución.
                    logging.warning(
                        "Telegram notification failed for %s: %s",
                        game["title"],
                        error
                    )

                    print(
                        "Notification remains PENDING. "
                        "It can be retried next time."
                    )

                    # Detener el bucle para no repetir fallos consecutivos.
                    break








        # 10. Ejecutar la automatización del navegador (RPA).
        print("\n[STEP 10] Starting browser automation...")
        print("-" * 65)

        if steam_giveaways:

            # Seleccionar el primer giveaway de Steam disponible.
            target_game = steam_giveaways[0]

            target_title = target_game["title"]

            print(f"Selected game: {target_title}")

            try:

                # Lanzar el flujo de Playwright.
                rpa_result = run_rpa_workflow(
                    target_title=target_title,
                    headless=False
                )

                # Guardar la ejecución exitosa en la base de datos.
                run_id = save_rpa_run(rpa_result)

                print(
                    "RPA execution saved successfully. "
                    f"Run ID: {run_id}"
                )

                print(
                    f"Browser result: {rpa_result['status']}"
                )

                print(
                    f"Detail page: {rpa_result['detail_url']}"
                )

            except RPAError as error:

                # Si la RPA falla, registrar el error.
                logging.error(
                    "Browser automation failed: %s",
                    error
                )

                # Guardar la ejecución fallida para análisis posterior.
                failed_result = {
                    "id": target_game.get("id"),
                    "url": target_game.get("url"),
                    "title": target_title,
                    "status": "FAILED",
                    "error_message": str(error)
                }

                failed_run_id = save_rpa_run(
                    failed_result
                )

                print(
                    "Failed RPA execution saved. "
                    f"Run ID: {failed_run_id}"
                )

        else:

            print("No Steam giveaway available for RPA.")






        # 11. Mostrar el historial de ejecuciones RPA.
        print("\n[STEP 11] RPA execution history")

        rpa_history = get_all_rpa_runs()

        print(
            f"Total RPA executions: {len(rpa_history)}"
        )

        # Mostrar solo las 5 ejecuciones más recientes.
        for run in rpa_history[:5]:

            print(
                f"Run #{run['run_id']} | "
                f"{run['target_title']} | "
                f"{run['status']}"
            )




        # 12. Generar los informes analíticos con Matplotlib.
        print("\n[STEP 12] Generating analytics reports...")
        print("-" * 65)

        try:

            analytics_results = generate_analytics()

            print(
                "Total giveaway records: "
                f"{analytics_results['giveaway_total']}"
            )

            print(
                "Total validation records: "
                f"{analytics_results['validation_total']}"
            )

            print(
                "Total RPA executions: "
                f"{analytics_results['rpa_total']}"
            )

            print("\nGenerated analytical charts:")

            for chart_path in analytics_results["chart_paths"]:
                print(chart_path)

            print("\nAnalytics completed successfully.")

        except Exception as error:

            # La analítica no debe detener el robot si falla.
            logging.exception(
                "Analytics generation failed: %s",
                error
            )

            print("Analytics could not be completed.")






        print("\nRobot execution completed successfully.")







    except GamerPowerAPIError as error:

        # Error al obtener los datos de la API.
        logging.error(
            "API collection failed: %s",
            error
        )

        print("\nUnable to retrieve giveaway data.")

    except sqlite3.Error as error:

        # Error en alguna operación de la base de datos.
        logging.error(
            "Database operation failed: %s",
            error
        )

        print("\nUnable to complete database operations.")

# python main.py
if __name__ == "__main__":
    main()
