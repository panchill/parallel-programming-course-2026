from pathlib import Path
import csv

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
GRAPH_DIR = ROOT / "graphs"
GRAPH_DIR.mkdir(exist_ok=True)

SOURCES = [
    ("Пул 200", "stage2-blocking-p200.txt", "#4477AA"),
    ("Пул 400", "stage2-blocking-p400.txt", "#EE6677"),
    ("Виртуальные потоки", "stage2-virtual.txt", "#228833"),
]


def read_results(filename):
    rows = []

    for line in (ROOT / filename).read_text(encoding="ascii").splitlines():
        parts = line.split()

        if len(parts) != 15 or parts[-1] not in ("HOLDS", "fails"):
            continue

        rows.append({
            "rate": int(parts[0]),
            "n": int(parts[1]),
            "p50ms": float(parts[2]),
            "p99ms": float(parts[3]),
            "late_pct": float(parts[5]),
            "partial_pct": float(parts[6]),
            "answered_pct": float(parts[7]),
            "wrong": int(parts[8]),
            "orphans": int(parts[9]),
            "limit": int(parts[10]),
            "threads": int(parts[12]),
            "status": parts[14],
        })

    if not rows:
        raise ValueError(f"Не найдены результаты в {filename}")

    return rows


series = [
    (label, read_results(filename), color)
    for label, filename, color in SOURCES
]

csv_path = ROOT / "stage2-results.csv"
with csv_path.open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow([
        "version", "rate", "n", "p50ms", "p99ms", "late_pct",
        "partial_pct", "answered_pct", "wrong", "orphans",
        "LIMIT", "threads", "status"
    ])

    for label, rows, _ in series:
        for row in rows:
            writer.writerow([
                label, row["rate"], row["n"], row["p50ms"],
                row["p99ms"], row["late_pct"], row["partial_pct"],
                row["answered_pct"], row["wrong"], row["orphans"],
                row["limit"], row["threads"], row["status"]
            ])


def make_graph(field, ylabel, threshold, output_name, ylim):
    fig, ax = plt.subplots(figsize=(9, 5))

    for label, rows, color in series:
        x = [row["rate"] for row in rows]
        y = [row[field] for row in rows]
        ax.plot(x, y, marker="o", linewidth=2, label=label, color=color)

        for row in rows:
            if row["status"] == "fails":
                ax.scatter(
                    row["rate"], row[field],
                    marker="x", s=120, linewidths=2.5,
                    color=color, zorder=5
                )
                if field == "answered_pct":
                    ax.annotate(
                        f'{row[field]:.2f}%',
                        (row["rate"], row[field]),
                        xytext=(5, -16),
                        textcoords="offset points",
                        fontsize=9,
                        color=color
                    )

    ax.axhline(
        threshold, color="black", linestyle="--",
        linewidth=1.5, label=f"Порог: {threshold}"
    )
    ax.set_title("Этап 2: × отмечает fails")
    ax.set_xlabel("Поисков в секунду")
    ax.set_ylabel(ylabel)
    ax.set_xlim(20, 310)
    ax.set_ylim(*ylim)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()

    path = GRAPH_DIR / output_name
    fig.savefig(path, dpi=160)
    plt.close(fig)
    print(path)


make_graph("p99ms", "p99, мс", 300, "stage2_p99.png", (280, 305))
make_graph(
    "answered_pct", "Получено ответов, %", 98,
    "stage2_answered.png", (30, 102)
)
print(csv_path)