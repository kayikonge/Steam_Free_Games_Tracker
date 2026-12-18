
"""
Automatic scheduling 
"""

import logging
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.events import (
    EVENT_JOB_EXECUTED,
    EVENT_JOB_ERROR
)

from main import main as run_full_tracker


logger = logging.getLogger(__name__)

# 1 minuto
RUN_INTERVAL_MINUTES = 1

# Función para ejecutar el tracker programado
def run_scheduled_job() -> None:

    logger.info("=" * 60)
    logger.info("Scheduled Steam Tracker execution started.")

    # Ejecuta tracker completo
    run_full_tracker()

    logger.info("Scheduled Steam Tracker execution finished.")
    logger.info("=" * 60)

# Función para manejar eventos de ejecución del trabajo programado
def job_event_listener(event) -> None:

    if event.exception:

        logger.error(
            "Scheduled job failed. Job ID: %s",
            event.job_id
        )

    else:

        logger.info(
            "Scheduled job completed successfully. Job ID: %s",
            event.job_id
        )

# Función para iniciar el programador de tareas
def start_scheduler() -> None:

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )
    )

    scheduler = BlockingScheduler()

    # Agrega un trabajo programado para ejecutar el tracker a intervalos regulares
    scheduler.add_job(
        run_scheduled_job,
        trigger="interval",
        minutes=RUN_INTERVAL_MINUTES,
        id="steam_tracker_job",
        name="Steam Free Games Tracker",
        next_run_time=datetime.now().astimezone(),
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300,
        replace_existing=True
    )

    # Agrega un listener para manejar eventos de ejecución del trabajo programado
    scheduler.add_listener(
        job_event_listener,
        EVENT_JOB_EXECUTED | EVENT_JOB_ERROR
    )

    print("=" * 65)
    print("          STEAM FREE GAMES TRACKER SCHEDULER")
    print("=" * 65)

    print(
        f"\nExecution interval: "
        f"{RUN_INTERVAL_MINUTES} minute(s)"
    )

    print("First execution: Immediately")
    print("Scheduler status: RUNNING")

    print("\nPress CTRL+C to stop the scheduler.")

    logger.info(
        "Scheduler initialized. Interval: %s minute(s).",
        RUN_INTERVAL_MINUTES
    )

    # Inicia el programador de tareas
    try:

        scheduler.start()
    # Manejo de interrupciones de teclado CTRL+C y salida del sistema
    except (KeyboardInterrupt, SystemExit):

        print("\nStopping Steam Tracker Scheduler...")

        if scheduler.running:
            scheduler.shutdown(wait=True)

        print("Scheduler stopped successfully.")


def main() -> None:

    start_scheduler()

# Punto de entrada del script, terminal comando: python -m tracker.scheduler
if __name__ == "__main__":
    main()
