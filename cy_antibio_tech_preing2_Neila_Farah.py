# Projet CY-Antibio-Tech préing 2
# Lecture d'un CSV labo, filtrage des mesures, création de 3 CSV et 3 graphiques

import csv
import math
import os
import random

INPUT_FOLDER = "input"
OUTPUT_FOLDER = "output"
IMAGES_FOLDER = "images"

ANTIBIOTIC_COLOR = "lightcoral"
PLACEBO_COLOR = "cornflowerblue"
TREATMENTS = ["Antibiotic", "Placebo"]


def find_column(headers, possible_names):
    for header in headers:
        for name in possible_names:
            if header.strip().lower() == name.lower():
                return header
    return None


def read_csv_file(file_path):
    # ouverture du fichier csv (utf-8-sig gère le BOM éventuel)
    with open(file_path, "r", newline="", encoding="utf-8-sig") as file:
        first_line = file.readline()
        file.seek(0)

        try:
            dialect = csv.Sniffer().sniff(first_line, delimiters=";,	")
        except csv.Error:
            dialect = csv.excel
            dialect.delimiter = ";"

        reader = csv.DictReader(file, dialect=dialect)
        if reader.fieldnames is None:
            raise ValueError("The CSV file has no header.")

        headers = []
        for header in reader.fieldnames:
            headers.append(header.strip())
        reader.fieldnames = headers

        rows = []
        for row in reader:
            if row and any(value is not None and value.strip() for value in row.values()):
                rows.append(row)

    return headers, rows


def get_columns(headers):
    columns = {
        "mouse": find_column(headers, ["mouse_id", "mouse_ID"]),
        "treatment": find_column(headers, ["treatment"]),
        "day": find_column(headers, ["experimental_day"]),
        "age": find_column(headers, ["mouse_age_days"]),
        "site": find_column(headers, ["sample_site"]),
        "counts": find_column(headers, [
            "counts_live_bacteria",
            "counts_live_bacteria_per_wet_g"
        ])
    }

    for key, value in columns.items():
        if value is None:
            raise ValueError("Missing required column: " + key)

    return columns


def convert_number(value):
    # parfois il y a une virgule à la place du point
    cleaned = value.strip().replace(",", ".")
    return float(cleaned)


def normalize_treatment(value):
    value = value.strip().lower()
    if "antibiot" in value or value == "abx":
        return "Antibiotic"
    if "placebo" in value:
        return "Placebo"
    return None


def normalize_site(value):
    value = value.strip().lower()
    if value in ["colon", "feces", "fecal", "faeces", "faecal"]:
        return "colon"
    if value in ["caecum", "cecum"]:
        return "caecum"
    if value == "ileum":
        return "ileum"
    return value


def prepare_data(rows, columns):
    fecal_data = []
    caecum_data = []
    ileum_data = []

    for row in rows:
        treatment = normalize_treatment(row[columns["treatment"]])
        site = normalize_site(row[columns["site"]])

        if treatment is None:
            continue

        try:
            bacteria_count = convert_number(row[columns["counts"]])
            mouse_age = convert_number(row[columns["age"]])
        except (ValueError, AttributeError):
            continue

        # pas de log10 si <= 0
        if bacteria_count <= 0:
            continue

        log_count = math.log10(bacteria_count)

        # colon c'est les données fécales
        if site == "colon":
            try:
                experimental_day = convert_number(row[columns["day"]])
            except (ValueError, AttributeError):
                continue

            fecal_data.append({
                "mouse_id": row[columns["mouse"]].strip(),
                "treatment": treatment,
                "experimental_day": experimental_day,
                "log10_live_bacteria": log_count
            })

        # temps 21 jours pour le caecum
        if mouse_age == 21 and site == "caecum":
            caecum_data.append({
                "treatment": treatment,
                "log10_live_bacteria": log_count
            })

        # temps 21 jours pour l'ileon
        if mouse_age == 21 and site == "ileum":
            ileum_data.append({
                "treatment": treatment,
                "log10_live_bacteria": log_count
            })

    return fecal_data, caecum_data, ileum_data


def draw_fecal_graph(data):
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(10, 7))

    grouped_data = {"Antibiotic": {}, "Placebo": {}}

    for row in data:
        treatment = row["treatment"]
        mouse = row["mouse_id"]
        day = row["experimental_day"]
        value = row["log10_live_bacteria"]

        if mouse not in grouped_data[treatment]:
            grouped_data[treatment][mouse] = {}
        if day not in grouped_data[treatment][mouse]:
            grouped_data[treatment][mouse][day] = []
        grouped_data[treatment][mouse][day].append(value)

    for treatment in TREATMENTS:
        values_by_day = {}

        for mouse, days in grouped_data[treatment].items():
            for day, values in days.items():
                mouse_average = sum(values) / len(values)
                if day not in values_by_day:
                    values_by_day[day] = []
                values_by_day[day].append(mouse_average)

        if not values_by_day:
            continue

        days = sorted(values_by_day.keys())

        # calcul du min, du max et de la moyenne (on fait des boucles)
        minimum_values = []
        for day in days:
            minimum_values.append(min(values_by_day[day]))

        maximum_values = []
        for day in days:
            maximum_values.append(max(values_by_day[day]))

        average_values = []
        for day in days:
            vals = values_by_day[day]
            average_values.append(sum(vals) / len(vals))

        if treatment == "Antibiotic":
            color = ANTIBIOTIC_COLOR
        else:
            color = PLACEBO_COLOR

        axes.fill_between(
            days, minimum_values, maximum_values,
            color=color, alpha=0.30, label=treatment
        )
        axes.plot(
            days, average_values,
            color=color, linestyle="--", linewidth=1.5
        )

    axes.set_title("Fecal live bacteria")
    axes.set_xlabel("Washout day")
    axes.set_ylabel("log10(live bacteria/wet g)")
    axes.grid(True, linestyle="--", alpha=0.5)
    axes.legend()
    figure.tight_layout()

    image_path = os.path.join(IMAGES_FOLDER, "fecal_graph.png")
    figure.savefig(image_path, dpi=200)
    plt.close(figure)
    print("Graph created:", image_path)


def draw_caecum_boxplot(data):
    # boxplot pour le caecum
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(9, 7))
    values_by_treatment = []
    positions = []
    colors = []
    labels = []

    pos = 1
    for treatment in TREATMENTS:
        values = []
        for row in data:
            if row["treatment"] == treatment:
                values.append(row["log10_live_bacteria"])

        if values:
            positions.append(pos)
            values_by_treatment.append(values)
            labels.append(treatment)
            if treatment == "Antibiotic":
                colors.append(ANTIBIOTIC_COLOR)
            else:
                colors.append(PLACEBO_COLOR)
            pos += 1

    if values_by_treatment:
        box_parts = axes.boxplot(
            values_by_treatment,
            positions=positions,
            widths=0.45,
            patch_artist=True
        )

        for box, color in zip(box_parts["boxes"], colors):
            box.set_facecolor(color)
            box.set_alpha(0.40)

        random_generator = random.Random(12)
        for position, values, color in zip(positions, values_by_treatment, colors):
            x_values = []
            for _ in values:
                x_values.append(position + random_generator.uniform(-0.06, 0.06))
            axes.scatter(x_values, values, color=color, alpha=0.70, s=35)

        axes.set_xticks(positions)
        axes.set_xticklabels(labels)

    axes.set_title("Caecal live bacteria")
    axes.set_xlabel("Treatment")
    axes.set_ylabel("log10(live bacteria/wet g)")
    axes.grid(True, linestyle="--", alpha=0.5)

    legend_handles = [
        plt.Line2D([0], [0], marker="o", color="w",
                   markerfacecolor=ANTIBIOTIC_COLOR, markersize=8,
                   label="Antibiotic"),
        plt.Line2D([0], [0], marker="o", color="w",
                   markerfacecolor=PLACEBO_COLOR, markersize=8,
                   label="Placebo")
    ]
    axes.legend(handles=legend_handles)
    figure.tight_layout()

    image_path = os.path.join(IMAGES_FOLDER, "caecum_boxplot.png")
    figure.savefig(image_path, dpi=200)
    plt.close(figure)
    print("Graph created:", image_path)


def draw_ileum_boxplot(data):
    # boxplot dédié à l'iléon (refait presque pareil que le caecum)
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(9, 7))
    values_by_treatment = []
    positions = []
    colors = []
    labels = []

    pos = 1
    for treatment in TREATMENTS:
        values = []
        for row in data:
            if row["treatment"] == treatment:
                values.append(row["log10_live_bacteria"])

        if values:
            positions.append(pos)
            values_by_treatment.append(values)
            labels.append(treatment)
            if treatment == "Antibiotic":
                colors.append(ANTIBIOTIC_COLOR)
            else:
                colors.append(PLACEBO_COLOR)
            pos += 1

    if values_by_treatment:
        box_parts = axes.boxplot(
            values_by_treatment,
            positions=positions,
            widths=0.45,
            patch_artist=True
        )

        for box, color in zip(box_parts["boxes"], colors):
            box.set_facecolor(color)
            box.set_alpha(0.40)

        random_generator = random.Random(12)
        for position, values, color in zip(positions, values_by_treatment, colors):
            x_values = []
            for _ in values:
                x_values.append(position + random_generator.uniform(-0.06, 0.06))
            axes.scatter(x_values, values, color=color, alpha=0.70, s=35)

        axes.set_xticks(positions)
        axes.set_xticklabels(labels)

    axes.set_title("Ileal live bacteria")
    axes.set_xlabel("Treatment")
    axes.set_ylabel("log10(live bacteria/wet g)")
    axes.grid(True, linestyle="--", alpha=0.5)

    legend_handles = [
        plt.Line2D([0], [0], marker="o", color="w",
                   markerfacecolor=ANTIBIOTIC_COLOR, markersize=8,
                   label="Antibiotic"),
        plt.Line2D([0], [0], marker="o", color="w",
                   markerfacecolor=PLACEBO_COLOR, markersize=8,
                   label="Placebo")
    ]
    axes.legend(handles=legend_handles)
    figure.tight_layout()

    image_path = os.path.join(IMAGES_FOLDER, "ileum_boxplot.png")
    figure.savefig(image_path, dpi=200)
    plt.close(figure)
    print("Graph created:", image_path)


def main():
    os.makedirs(INPUT_FOLDER, exist_ok=True)
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    os.makedirs(IMAGES_FOLDER, exist_ok=True)

    csv_files = []
    for file_name in sorted(os.listdir(INPUT_FOLDER)):
        if file_name.lower().endswith(".csv"):
            csv_files.append(file_name)

    if not csv_files:
        print("Please put the laboratory CSV file in the input folder.")
        return

    if len(csv_files) > 1:
        print("Several CSV files found. The first one will be used:", csv_files[0])

    input_path = os.path.join(INPUT_FOLDER, csv_files[0])
    print("Reading:", input_path)

    try:
        headers, rows = read_csv_file(input_path)
        columns = get_columns(headers)
        print("Number of rows read:", len(rows))

        fecal_data, caecum_data, ileum_data = prepare_data(rows, columns)

        # sauvegarde des 3 csv séparément 
        fecal_path = os.path.join(OUTPUT_FOLDER, "fecal_data.csv")
        with open(fecal_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["mouse_id", "treatment", "experimental_day", "log10_live_bacteria"],
                delimiter=";"
            )
            writer.writeheader()
            writer.writerows(fecal_data)
        print("CSV file created:", fecal_path)

        caecum_path = os.path.join(OUTPUT_FOLDER, "caecum_data.csv")
        with open(caecum_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["treatment", "log10_live_bacteria"],
                delimiter=";"
            )
            writer.writeheader()
            writer.writerows(caecum_data)
        print("CSV file created:", caecum_path)

        ileum_path = os.path.join(OUTPUT_FOLDER, "ileum_data.csv")
        with open(ileum_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["treatment", "log10_live_bacteria"],
                delimiter=";"
            )
            writer.writeheader()
            writer.writerows(ileum_data)
        print("CSV file created:", ileum_path)

        draw_fecal_graph(fecal_data)
        draw_caecum_boxplot(caecum_data)
        draw_ileum_boxplot(ileum_data)

        print("All files and graphs have been created.")

    except (ValueError, KeyError) as error:
        print("The CSV file could not be processed:", error)


if __name__ == "__main__":
    main()
