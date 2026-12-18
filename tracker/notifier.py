
"""
Telegram 
"""

import os
from pathlib import Path
from typing import Any
import time
import requests
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT_DIR / ".env"

# Telegram BOT API
TELEGRAM_API_BASE = "https://api.telegram.org"
REQUEST_TIMEOUT = 15


class TelegramBotError(RuntimeError):
    pass

# Funcion para cargar la configuracion del bot de telegram desde el archivo .env
def load_telegram_config(
    require_chat_id: bool = True
) -> tuple[str, str | None]:

    load_dotenv(dotenv_path=ENV_FILE)

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if not bot_token:
        raise TelegramBotError(
            "TELEGRAM_BOT_TOKEN is missing from the .env file."
        )

    if require_chat_id and not chat_id:
        raise TelegramBotError(
            "TELEGRAM_CHAT_ID is missing from the .env file."
        )

    return bot_token, chat_id or None

# Funcion para enviar una solicitud a la API de Telegram

def telegram_api_request(
    method: str,
    bot_token: str,
    
    payload: dict[str, Any] | None = None,

    max_attempts: int = 3,
) -> dict[str, Any]:

    # Construir la URL de la API de Telegram
    url = (
        f"{TELEGRAM_API_BASE}/bot{bot_token}/{method}"
    )

    response = None
    last_error = None

    # Reintentar solo fallos de red (timeout, conexión, DNS...).
    for attempt in range(max_attempts):
        try:
            response = requests.post(
                url,
                json=payload or {},
                timeout=REQUEST_TIMEOUT
            )
            break   # Petición completada: salir del bucle.

        except requests.RequestException as error:
            last_error = error
            if attempt < max_attempts - 1:
                # Retroceso exponencial: 1 s, 2 s, 4 s...
                time.sleep(2 ** attempt)
                continue

    # Si se agotaron los intentos sin respuesta, lanzar error.
    if response is None:
        raise TelegramBotError(
            "Could not connect to Telegram. "
            "Check your internet connection."
        ) from last_error

    # Decodificar JSON.
    try:
        data = response.json()
    except ValueError:
        raise TelegramBotError(
            "Telegram returned an invalid response."
        ) from None

    # Errores de la API de Telegram (no se reintentan).
    if not response.ok or not data.get("ok"):
        description = data.get(
            "description",
            "Unknown Telegram API error."
        )

        raise TelegramBotError(
            f"Telegram API request failed: {description}"
        )

    return data


def get_chat_id_from_updates() -> int | None:
    """
    Detecta el ID de chat privado a partir de los mensajes entrantes recientes.

    El usuario debe enviar primero un mensaje al bot.
    Esta función no modifica el archivo .env.
    """

    # Cargar la configuración del bot de Telegram sin requerir el ID de chat
    bot_token, _ = load_telegram_config(
        require_chat_id=False
    )

    # Solicitar los últimos mensajes entrantes al bot
    data = telegram_api_request(
        "getUpdates",
        bot_token,
        {
            "limit": 100,
            "timeout": 0
        }
    )

    updates = data.get("result", [])

    # Recorrer los mensajes en orden inverso para encontrar el último mensaje privado
    for update in reversed(updates):

        message = (
            update.get("message")
            or update.get("edited_message")
        )

        if not message:
            continue

        chat = message.get("chat", {})

        # Verificar si el mensaje proviene de un chat privado
        if chat.get("type") == "private":

            chat_id = chat.get("id")

            if chat_id is not None:

                print(
                    "Telegram user detected: "
                    f"{chat.get('first_name', 'User')}"
                )

                return int(chat_id)

    return None

# Funcion para enviar un mensaje de prueba a un chat de Telegram
def send_telegram_message(
    message: str
) -> dict[str, Any]:

    bot_token, chat_id = load_telegram_config()

    # Validar que el mensaje no esté vacío
    if not message or not message.strip():
        raise ValueError("Telegram message cannot be empty.")

    # Enviar la solicitud a la API de Telegram para enviar el mensaje
    data = telegram_api_request(
        "sendMessage",
        bot_token,
        {
            "chat_id": chat_id,
            "text": message
        }
    )

    return data["result"]

# Funcion principal para ejecutar el flujo de notificación de Telegram
def main() -> None:

    print("=" * 60)
    print("       STEAM TRACKER - TELEGRAM NOTIFIER")
    print("=" * 60)

    try:

        # 1. Cargar la configuración de Telegram
        print("\n[STEP 1] Loading Telegram configuration...")

        _, chat_id = load_telegram_config(
            require_chat_id=False
        )

        print("Bot token loaded successfully.")

        # 2. Detectar el ID de chat si no está presente en la configuración
        if not chat_id:

            print("\n[STEP 2] Detecting Telegram Chat ID...")

            detected_chat_id = get_chat_id_from_updates()

            if detected_chat_id is None:

                print("No incoming private message was found.")
                print(
                    "Open your Telegram bot, send /start "
                    "and then send a message."
                )
                print(
                    "After that, run python -m tracker.notifier "
                    "again."
                )

                return

            print(f"\nDetected Chat ID: {detected_chat_id}")

            print(
                "\nCopy this ID into TELEGRAM_CHAT_ID "
                "in your local .env file."
            )

            print("Then run this module again.")

            return

        print("Chat ID loaded successfully.")

        # 3. Enviar un mensaje de prueba para verificar la conexión
        print("\n[STEP 3] Sending test message...")

        sent_message = send_telegram_message(
            "Steam Free Games Tracker\n\n"
            "Telegram connection successful!\n"
            "The robot can now send game giveaway notifications."
        )

        print(
            "Telegram message sent successfully. "
            f"Message ID: {sent_message['message_id']}"
        )

        print("\nTelegram notification test completed.")

    except TelegramBotError as error:

        print(f"\nTelegram error: {error}")

    except ValueError as error:

        print(f"\nConfiguration error: {error}")

#Comando python -m tracker.notifier
if __name__ == "__main__":
    main()
