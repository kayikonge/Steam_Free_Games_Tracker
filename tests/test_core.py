
"""
tests
"""

import unittest
import tempfile


import requests

from unittest.mock import patch

from tracker.api_client import (
    fetch_giveaways,
    GamerPowerAPIError
)

from tracker.notifier import (
    telegram_api_request,
    TelegramBotError
)


from pathlib import Path


from tracker.processor import process_giveaways
from tracker.reconciler import reconcile_giveaway
from tracker.scraper import (
    scrape_giveaway_page,
    ScrapingError
)

from tracker.database import (
    save_giveaways,
    get_all_giveaways,
    get_pending_telegram_notifications,
    mark_telegram_notifications_sent,
    save_validation_results,
    get_all_validation_results,
    save_rpa_run,
    get_all_rpa_runs
)

# Clase que agrupa todas las pruebas del robot.
class TestSteamTracker(unittest.TestCase):
    
    # Test para comprobar la clasificación de ofertas y la eliminación de duplicados.
    def test_processor_classifies_and_removes_duplicates(self):
        """Comprueba la clasificación y la eliminación de duplicados."""

        # Datos de entrada con un duplicado (id=101 repetido).
        raw_data = [
            {
                "id": 101,
                "title": "Example Free to Keep Game",
                "platforms": "Steam",
                "description": "You can keep this game forever."
            },
            {
                "id": 101,
                "title": "Example Free to Keep Game",
                "platforms": "Steam",
                "description": "Duplicate record."
            },
            {
                "id": 102,
                "title": "Example Free Weekend Game",
                "platforms": "Steam",
                "description": "Play during the free weekend."
            }
        ]

        # Procesar: debe clasificar y eliminar el duplicado.
        results = process_giveaways(raw_data)

        # Se esperan 2 registros tras eliminar el duplicado.
        self.assertEqual(len(results), 2)

        # Mapear título -> categoría para comprobar cada uno.
        categories = {
            item["title"]: item["offer_category"]
            for item in results
        }

        self.assertEqual(
            categories["Example Free to Keep Game"],
            "FREE_TO_KEEP"
        )

        self.assertEqual(
            categories["Example Free Weekend Game"],
            "FREE_WEEKEND"
        )

        print("\nProcessor test passed.")

    # Test para comprobar que el reconciler detecta títulos idénticos.
    def test_reconciler_matches_identical_titles(self):
        """Comprueba la comparación de títulos entre la API y la página web."""

        # Título idéntico en API y en la página web.
        api_data = {
            "title": "Example Steam Giveaway"
        }

        scraped_data = {
            "title": "Example Steam Giveaway",
            "description": "Example game description.",
            "claim_instructions": [
                "Visit the giveaway page."
            ]
        }

        result = reconcile_giveaway(
            api_data,
            scraped_data
        )

        # Títulos iguales -> MATCH y similitud 1.0.
        self.assertEqual(
            result["title_status"],
            "MATCH"
        )

        # Con descripción e instrucciones -> CONSISTENT.
        self.assertEqual(
            result["reconciliation_status"],
            "CONSISTENT"
        )

        self.assertEqual(
            result["title_similarity"],
            1.0
        )

        print("\nReconciliation test passed.")

    # Test para comprobar que el scraper rechaza URLs de dominios no permitidos.
    def test_scraper_rejects_external_websites(self):
        """Comprueba que el scraper bloquea sitios web no permitidos."""

        # example.com no está en ALLOWED_HOSTS -> debe lanzar ScrapingError.
        with self.assertRaises(ScrapingError):

            scrape_giveaway_page(
                "https://example.com/not-a-giveaway"
            )

        print("\nScraper URL validation test passed.")





    # Test para comprobar que el procesador maneja una lista vacía sin errores.
    def test_processor_handles_empty_input(self):
        """Comprueba que el procesador maneja una respuesta vacía de la API."""

        # Entrada vacía -> debe devolver lista vacía.
        results = process_giveaways([])

        self.assertEqual(results, [])

        print("\nEmpty input test passed.")

    # Test para comprobar que el reconciler detecta títulos completamente distintos.
    def test_reconciler_detects_mismatched_titles(self):
        """Comprueba que se detectan títulos completamente distintos."""

        # Dos títulos sin relación entre sí.
        api_data = {
            "title": "Ancient Kingdom Dragon Strategy Giveaway"
        }

        scraped_data = {
            "title": "Quantum Racing Simulator Puzzle Bundle",
            "description": "Example description.",
            "claim_instructions": [
                "Example instruction."
            ]
        }

        result = reconcile_giveaway(
            api_data,
            scraped_data
        )

        # Similitud muy baja -> MISMATCH en título y en resultado global.
        self.assertEqual(
            result["title_status"],
            "MISMATCH"
        )

        self.assertEqual(
            result["reconciliation_status"],
            "MISMATCH"
        )

        print("\nTitle mismatch test passed.")

    # Test para comprobar que el reconciler detecta información incompleta.
    def test_reconciler_handles_missing_claim_instructions(self):
        """Comprueba que se detecta información incompleta en la página web."""

        # Título igual, pero sin instrucciones de reclamo.
        api_data = {
            "title": "Example Steam Giveaway"
        }

        scraped_data = {
            "title": "Example Steam Giveaway",
            "description": "Example game description.",
            "claim_instructions": []
        }

        result = reconcile_giveaway(
            api_data,
            scraped_data
        )

        # Título coincide -> MATCH.
        self.assertEqual(
            result["title_status"],
            "MATCH"
        )

        # Hay descripción pero no instrucciones -> PARTIAL.
        self.assertTrue(
            result["has_description"]
        )

        self.assertFalse(
            result["has_claim_instructions"]
        )

        self.assertEqual(
            result["reconciliation_status"],
            "PARTIAL"
        )

        print("\nMissing claim instructions test passed.")







    # Test para comprobar que el cliente API gestiona un fallo de red.
    # Se simula ConnectionError con patch sobre requests.Session.get.
    @patch(
        "requests.Session.get",
        side_effect=requests.ConnectionError(
            "Simulated API network failure"
        )
    )
    def test_api_client_handles_network_failure(self, mock_get):
        """Comprueba el manejo de errores de la API ante un fallo de red."""

        # Con max_retries=1 no hay reintentos -> debe lanzar GamerPowerAPIError.
        with self.assertRaises(GamerPowerAPIError):

            fetch_giveaways(
                max_retries=1
            )

        # Verificar que solo se hizo una petición.
        mock_get.assert_called_once()

        print("\nAPI network failure test passed.")

    # Test para comprobar que el scraper gestiona un fallo de red.
    @patch(
        "requests.Session.get",
        side_effect=requests.ConnectionError(
            "Simulated webpage network failure"
        )
    )
    def test_scraper_handles_network_failure(self, mock_get):
        """Comprueba el manejo de errores del scraper ante un fallo de red."""

        # La descarga falla -> debe lanzar ScrapingError.
        with self.assertRaises(ScrapingError):

            scrape_giveaway_page(
                "https://www.gamerpower.com/example"
            )

        mock_get.assert_called_once()

        print("\nScraper network failure test passed.")

    # Test para comprobar que el notifier gestiona un fallo de red.
    @patch(
        "requests.post",
        side_effect=requests.ConnectionError(
            "Simulated Telegram network failure"
        )
    )

    def test_telegram_handles_network_failure(self, mock_post):
        """Comprueba el manejo de errores de Telegram ante un fallo de red."""

        # Cualquier fallo de red al enviar -> TelegramBotError.
        with self.assertRaises(TelegramBotError):

            telegram_api_request(
                "sendMessage",
                "FAKE_TEST_TOKEN",
                {
                    "chat_id": "123456789",
                    "text": "Test message"
                },
                max_attempts=1,
            )

        mock_post.assert_called_once()

        print("\nTelegram network failure test passed.")





    # Test de integración de la base de datos:
    # inserción, actualización, notificaciones, validación e historial RPA.
    def test_database_persistence_and_notifications(self):
        """Comprueba la inserción, actualización e historial de ejecuciones en la base de datos."""

        # Base de datos temporal para no tocar la real.
        with tempfile.TemporaryDirectory() as temporary_folder:

            test_db = (
                Path(temporary_folder) / "test_tracker.db"
            )

            # Registro de ejemplo para las pruebas.
            giveaway = {
                "id": "TEST101",
                "title": "Example Steam Giveaway",
                "worth": "$9.99",
                "platforms": "PC, Steam",
                "api_type": "Game",
                "end_date": "N/A",
                "url": "https://example.com/giveaway",
                "is_steam": True,
                "offer_category": "STEAM_KEY_GIVEAWAY"
            }

            # Primera inserción -> 1 nuevo, 0 actualizados.
            inserted, updated = save_giveaways(
                [giveaway],
                test_db
            )

            self.assertEqual(inserted, 1)
            self.assertEqual(updated, 0)

            # Guardar el mismo registro -> 0 nuevos, 1 actualizado.
            inserted, updated = save_giveaways(
                [giveaway],
                test_db
            )

            self.assertEqual(inserted, 0)
            self.assertEqual(updated, 1)

            saved_games = get_all_giveaways(test_db)

            self.assertEqual(len(saved_games), 1)

            # El registro nuevo debe estar PENDING.
            pending = get_pending_telegram_notifications(
                test_db
            )

            self.assertEqual(len(pending), 1)

            # Marcarlo como SENT -> debe salir de la lista de pendientes.
            updated_count = mark_telegram_notifications_sent(
                ["id:TEST101"],
                test_db
            )

            self.assertEqual(updated_count, 1)

            pending = get_pending_telegram_notifications(
                test_db
            )

            self.assertEqual(len(pending), 0)

            # Persistencia de resultados de validación.
            validation = {
                "id": "TEST101",
                "url": "https://example.com/giveaway",
                "title": "Example Steam Giveaway",
                "status": "CONSISTENT",
                "details": {
                    "title_similarity": 1.0,
                    "title_status": "MATCH",
                    "has_description": True,
                    "has_claim_instructions": True
                },
                "scraped_data": {
                    "title": "Example Steam Giveaway",
                    "description": "Example description.",
                    "meta_description": "Example meta description.",
                    "about_items": ["Example about section."],
                    "claim_instructions": ["Visit the page."],
                    "http_status": 200
                }
            }

            inserted, updated = save_validation_results(
                [validation],
                test_db
            )

            self.assertEqual(inserted, 1)
            self.assertEqual(updated, 0)

            validations = get_all_validation_results(
                test_db
            )

            self.assertEqual(len(validations), 1)

            self.assertEqual(
                validations[0]["reconciliation_status"],
                "CONSISTENT"
            )

            # Persistencia del historial RPA.
            run_id = save_rpa_run(
                {
                    "target_title": "Example Steam Giveaway",
                    "detail_title": "Example Steam Giveaway",
                    "detail_url": "https://example.com/giveaway",
                    "status": "SUCCESS"
                },
                test_db
            )

            # Primera inserción -> run_id = 1.
            self.assertEqual(run_id, 1)

            history = get_all_rpa_runs(test_db)

            self.assertEqual(len(history), 1)

            self.assertEqual(
                history[0]["status"],
                "SUCCESS"
            )

            print("\nDatabase persistence test passed.")

# python -m unittest discover -s tests -v
if __name__ == "__main__":
    unittest.main(verbosity=2)
