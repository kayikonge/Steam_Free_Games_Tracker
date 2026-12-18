
"""
matplotlib
"""

import logging
from collections import Counter
from pathlib import Path

import matplotlib

# Matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from tracker.database import (
    get_all_giveaways,
    get_all_validation_results,
    get_all_rpa_runs
)


# Direccion del directorio raíz y del directorio de informes
ROOT_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT_DIR / "reports"

logger = logging.getLogger(__name__)

# Función para crear el directorio de informes si no existe
def create_report_directory() -> None:

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

# Función para contar las ocurrencias de un campo en los registros de la base de datos
def count_values(
    records: list[dict],
    field: str,
    default: str = "UNKNOWN"
) -> Counter:
    # Contar las ocurrencias de un campo específico en una lista de registros de la base de datos.

    values = [
        str(record.get(field) or default)
        for record in records
    ]

    return Counter(values)

# Función para generar un gráfico circular (pie chart)
def generate_pie_chart(
    counts: Counter,
    title: str,
    output_path: Path
) -> None:
    # Generar y guardar un gráfico circular (pie chart).

    labels = list(counts.keys())
    values = list(counts.values())

    fig, ax = plt.subplots(figsize=(9, 6))

    # Si hay valores, generar el gráfico circular
    if values:

        ax.pie(
            values,
            labels=labels,
            autopct="%1.1f%%",
            startangle=90
        )

        ax.axis("equal")

    # Si no hay valores, mostrar un mensaje de "No data available"
    else:

        ax.text(
            0.5,
            0.5,
            "No data available",
            horizontalalignment="center",
            verticalalignment="center",
            transform=ax.transAxes
        )

        ax.axis("off")

    # Establecer el título del gráfico
    ax.set_title(title, fontsize=14)

    fig.tight_layout()

    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close(fig)

    logger.info("Chart saved: %s", output_path)

# Función para generar un gráfico de barras (bar chart)
def generate_bar_chart(
    counts: Counter,
    title: str,
    x_label: str,
    y_label: str,
    output_path: Path
) -> None:
    # Generar y guardar un gráfico de barras (bar chart).

    labels = list(counts.keys())
    values = list(counts.values())

    fig, ax = plt.subplots(figsize=(9, 6))

    # Si hay valores, generar el gráfico de barras
    if values:

        bars = ax.bar(
            labels,
            values
        )

        # Agregar etiquetas a las barras
        ax.bar_label(
            bars,
            padding=3
        )

        ax.set_ylabel(y_label)
        ax.set_xlabel(x_label)

        ax.tick_params(
            axis="x",
            labelrotation=15
        )

        ax.grid(
            axis="y",
            linestyle="--",
            alpha=0.4
        )

    # Si no hay valores, mostrar un mensaje de "No data available"
    else:

        ax.text(
            0.5,
            0.5,
            "No data available",
            horizontalalignment="center",
            verticalalignment="center",
            transform=ax.transAxes
        )

        ax.axis("off")

    ax.set_title(title, fontsize=14)

    fig.tight_layout()

    fig.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close(fig)

    logger.info("Chart saved: %s", output_path)

# Función principal para generar los análisis de la base de datos
def generate_analytics() -> dict:
    # Generar análisis de la base de datos y guardar gráficos en el directorio de informes.

    create_report_directory()

    logger.info("Starting database analytics.")

    # 1. Leer los registros de la base de datos
    giveaways = get_all_giveaways()

    validations = get_all_validation_results()

    rpa_runs = get_all_rpa_runs()

    # 2. Contar las ocurrencias de categorías, resultados de validación y estados de ejecución de RPA
    category_counts = count_values(
        giveaways,
        "offer_category"
    )

    validation_counts = count_values(
        validations,
        "reconciliation_status"
    )

    rpa_counts = count_values(
        rpa_runs,
        "status"
    )

    # 3. Generar gráfico circular de categorías de giveaways.
    category_chart = (
        REPORT_DIR / "giveaway_categories.png"
    )

    generate_pie_chart(
        category_counts,
        "Steam Giveaway Categories",
        category_chart
    )

    # 4. Generar gráfico de barras de resultados de validación.
    validation_chart = (
        REPORT_DIR / "validation_status.png"
    )

    generate_bar_chart(
        validation_counts,
        "Webpage Reconciliation Results",
        "Validation Status",
        "Number of Records",
        validation_chart
    )

    # 5. Generar gráfico de barras de estados de ejecución de RPA.
    rpa_chart = (
        REPORT_DIR / "rpa_execution_status.png"
    )

    generate_bar_chart(
        rpa_counts,
        "RPA Execution Results",
        "Execution Status",
        "Number of Executions",
        rpa_chart
    )

    # 6. Devolver un diccionario con los resultados del análisis y las rutas de los gráficos generados.
    return {
        "giveaway_total": len(giveaways),
        "validation_total": len(validations),
        "rpa_total": len(rpa_runs),
        "category_counts": dict(category_counts),
        "validation_counts": dict(validation_counts),
        "rpa_counts": dict(rpa_counts),
        "chart_paths": [
            category_chart,
            validation_chart,
            rpa_chart
        ]
    }

# Función principal para ejecutar el módulo de análisis de forma independiente
def main() -> None:

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )
    )

    print("=" * 65)
    print("          STEAM TRACKER - DATA ANALYTICS")
    print("=" * 65)

    try:

        # 1. Leer los registros de la base de datos y generar análisis
        print("\n[STEP 1] Reading SQLite database...")

        results = generate_analytics()

        # 2. Mostrar estadísticas de la base de datos
        print("\n[STEP 2] Database statistics")

        print(
            f"Total giveaway records: "
            f"{results['giveaway_total']}"
        )

        print(
            f"Total validation records: "
            f"{results['validation_total']}"
        )

        print(
            f"Total RPA executions: "
            f"{results['rpa_total']}"
        )

        # 3. Mostrar estadísticas de categorías, resultados de validación y estados de ejecución de RPA
        print("\n[STEP 3] Giveaway category statistics")

        for category, count in (
            results["category_counts"].items()
        ):
            print(f"{category}: {count}")

        # 4. Mostrar estadísticas de resultados de validación
        print("\n[STEP 4] Webpage validation statistics")

        for status, count in (
            results["validation_counts"].items()
        ):
            print(f"{status}: {count}")

        # 5. Mostrar estadísticas de estados de ejecución de RPA
        print("\n[STEP 5] RPA execution statistics")

        for status, count in (
            results["rpa_counts"].items()
        ):
            print(f"{status}: {count}")

        print("\n[STEP 6] Generated charts")

        for path in results["chart_paths"]:
            print(path)

        print("\nData analytics completed successfully.")

    # Manejo de errores generales
    except Exception:

        logger.exception(
            "Analytics execution failed."
        )

        print("\nUnable to generate analytical reports.")

# python -m tracker.analytics
if __name__ == "__main__":
    main()
