# Steam Free Games Tracker

**Python-based Software Robot for Steam Giveaway Monitoring, Web Scraping, RPA and Data Analysis**

## 1. Descripción del proyecto

Steam Free Games Tracker es un Software Robot desarrollado en Python como parte de la práctica 2 de la asignatura de Robótica.

Su objetivo es automatizar la recopilación, el procesamiento, la validación y el seguimiento de promociones de videojuegos relacionados con Steam.

El sistema combina técnicas de programación, automatización robótica de procesos (RPA) y análisis de datos para obtener información de promociones, contrastar los datos obtenidos desde distintas fuentes y generar notificaciones y resultados estadísticos.

El robot utiliza la API de GamerPower como fuente inicial de información y complementa estos datos mediante Web Scraping y automatización de navegador con Playwright.

## 2. Funcionalidades principales

El sistema incluye las siguientes funcionalidades:

1. **API Data Collection:** obtención automática de promociones de videojuegos mediante la API de GamerPower.

2. **Data Processing:** normalización de datos, clasificación de promociones y eliminación de registros duplicados.

3. **Web Scraping:** extracción de información de páginas públicas de promociones mediante Requests y BeautifulSoup.

4. **Data Reconciliation:** comparación de los títulos y la información disponible en la API y en las páginas web para detectar posibles discrepancias.

5. **SQLite Persistence:** almacenamiento de promociones, resultados de validación e historial de ejecuciones RPA en una base de datos SQLite.

6. **Playwright RPA:** automatización del navegador Chromium para navegar por GamerPower, localizar promociones y acceder a sus páginas de detalle.

7. **Telegram Notifications:** envío de notificaciones cuando se detectan nuevas promociones pendientes de notificación.

8. **Automatic Scheduling:** ejecución periódica del robot mediante APScheduler.

9. **Data Analytics:** generación de gráficos estadísticos utilizando Matplotlib.

10. **Automated Testing:** pruebas unitarias y de integración mediante el módulo unittest de Python.

## 3. Arquitectura del sistema

El flujo general de ejecución es el siguiente:

```text
GamerPower API
      |
      v
API Client
      |
      v
Data Processor
      |
      v
SQLite Database
      |
      v
Web Scraping
      |
      v
Data Reconciliation
      |
      v
Validation Results
      |
      v
Telegram Notifications
      |
      v
Playwright RPA
      |
      v
RPA Execution History
      |
      v
Matplotlib Analytics
```

APScheduler permite ejecutar periódicamente el flujo principal del sistema.

## 4. Tecnologías utilizadas

| Tecnología | Utilización |
|---|---|
| Python | Lenguaje principal |
| Requests | Peticiones HTTP |
| BeautifulSoup4 | Análisis de documentos HTML |
| SQLite3 | Persistencia de datos |
| Playwright | Automatización del navegador |
| Telegram Bot API | Envío de notificaciones |
| python-dotenv | Gestión de variables de entorno |
| APScheduler | Programación de tareas periódicas |
| Matplotlib | Visualización y análisis de datos |
| unittest | Pruebas automatizadas |

## 5. Estructura del proyecto

```text
Steam_Free_Games_Tracker/
│
├── main.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── tracker/
│   ├── __init__.py
│   ├── api_client.py
│   ├── processor.py
│   ├── scraper.py
│   ├── reconciler.py
│   ├── database.py
│   ├── rpa_checker.py
│   ├── notifier.py
│   ├── scheduler.py
│   └── analytics.py
│
├── tests/
│   └── test_core.py
│
├── data/
│   └── steam_tracker.db
│
├── logs/
├── reports/
└── screenshots/
```

Los directorios `data`, `logs`, `reports` y `screenshots` almacenan respectivamente la base de datos, los registros de ejecución, los gráficos y las capturas del navegador.

## 6. Requisitos e instalación

### Requisitos previos

- Python 3.10 o superior.
- Conexión a Internet.
- Cuenta de Telegram para recibir notificaciones.

### Instalación en Windows PowerShell

Crear un entorno virtual:

```powershell
py -m venv .venv
```

Activar el entorno:

```powershell
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
python -m pip install -r requirements.txt
```

Instalar Chromium para Playwright:

```powershell
python -m playwright install chromium
```

## 7. Configuración de Telegram

El proyecto utiliza variables de entorno para proteger las credenciales del bot.

Crear un archivo `.env` en el directorio raíz, tomando como referencia `.env.example`.

Contenido:

```text
TELEGRAM_BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID=YOUR_TELEGRAM_CHAT_ID
```

Es necesario sustituir los valores de ejemplo por las credenciales reales.

El archivo `.env` contiene información privada y no debe compartirse ni incluirse en el repositorio o en la entrega pública del proyecto.

## 8. Ejecución del programa

### Ejecución principal

Desde el directorio raíz:

```powershell
python main.py
```

Este comando ejecuta el proceso principal de recopilación, procesamiento, validación, notificación, automatización RPA y análisis.

### Ejecución del planificador

```powershell
python -m tracker.scheduler
```

El intervalo de ejecución se configura mediante la variable `RUN_INTERVAL_MINUTES` del archivo `tracker/scheduler.py`.

El planificador inicia una primera ejecución al arrancar y continúa según el intervalo configurado.

Para detenerlo, utilizar `Ctrl + C`.

### Ejecución independiente de Analytics

```powershell
python -m tracker.analytics
```

### Ejecución de las pruebas automatizadas

```powershell
python -m unittest discover -s tests -v
```

## 9. Clasificación de promociones

El sistema utiliza las siguientes categorías:

| Categoría | Descripción |
|---|---|
| FREE_TO_KEEP | Promoción identificada como gratuita para conservar |
| FREE_WEEKEND | Promoción de acceso gratuito limitado a un fin de semana |
| FREE_TO_PLAY | Juego identificado como gratuito para jugar |
| STEAM_KEY_GIVEAWAY | Sorteo o distribución de una clave de Steam |
| UNKNOWN | Información insuficiente para asignar una categoría |

La clasificación utiliza palabras clave presentes en la información disponible. Por tanto, una clasificación no constituye por sí misma una confirmación de propiedad permanente del videojuego.

## 10. Base de datos y resultados

SQLite almacena la información en el archivo:

`data/steam_tracker.db`

La base de datos contiene tres tablas principales:

- `giveaways`: información de las promociones recopiladas.
- `validation_results`: resultados de Scraping y comparación de información.
- `rpa_runs`: historial de ejecuciones del navegador automatizado.

Los gráficos generados por Analytics se almacenan en el directorio `reports/`:

- `giveaway_categories.png`
- `validation_status.png`
- `rpa_execution_status.png`

Las capturas de las operaciones RPA se almacenan en `screenshots/`.

## 11. Pruebas realizadas

El proyecto incluye pruebas automatizadas para comprobar:

- Clasificación y eliminación de registros duplicados.
- Gestión de respuestas vacías.
- Comparación de títulos y detección de discrepancias.
- Detección de información incompleta en páginas web.
- Validación de direcciones URL.
- Gestión de errores de conexión de la API.
- Gestión de errores de Web Scraping.
- Gestión de errores de Telegram.
- Persistencia, actualización y lectura de registros SQLite.
- Gestión del estado de las notificaciones.

En la última ejecución de la batería de pruebas se obtuvieron los siguientes resultados:

**10 pruebas ejecutadas correctamente, sin errores ni fallos.**

Para repetirlas:

```powershell
python -m unittest discover -s tests -v
```

## 12. Consideraciones y limitaciones

- La disponibilidad de las promociones depende de la información publicada por GamerPower.
- La estructura HTML de las páginas web puede cambiar, por lo que los selectores de Scraping y RPA pueden requerir mantenimiento.
- El resultado `CONSISTENT` indica coherencia entre los datos comparados, pero no garantiza por sí solo la legitimidad de una promoción ni la propiedad permanente del videojuego.
- La automatización RPA trabaja con páginas públicas y no realiza inicio de sesión ni reclamación automática de juegos.
- El planificador requiere que el proceso Python permanezca activo.
- Las notificaciones requieren una conexión disponible con Telegram.

## 13. Referencias

- GamerPower API: https://www.gamerpower.com/api-read
- Playwright Documentation: https://playwright.dev/python/
- Beautiful Soup Documentation: https://www.crummy.com/software/BeautifulSoup/bs4/doc/
- Python Documentation: https://docs.python.org/3/
- SQLite Documentation: https://www.sqlite.org/docs.html
- Matplotlib Documentation: https://matplotlib.org/stable/
- APScheduler Documentation: https://apscheduler.readthedocs.io/en/3.x/
- Telegram Bot API: https://core.telegram.org/bots/api

---

**Proyecto desarrollado como trabajo individual para la asignatura de Robótica.**