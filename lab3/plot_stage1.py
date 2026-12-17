import csv
from pathlib import Path

import matplotlib.pyplot as plt


root = Path(__file__).resolve().parent
csv_file = root / "bench-stage1-sweep.csv"
output_dir = root / "graphs"
output_dir.mkdir(exist_ok=True)

queries = ("Q1", "Q2", "Q6", "Q11")
threads = (1, 2, 4, 8, 12, 24)
versions = ("Static", "Dynamic")

data = {
    query: {version: {} for version in versions}
    for query in queries
}

with csv_file.open(encoding="utf-8-sig", newline="") as file:
    for row in csv.DictReader(file):
        query = row["Query"]
        version = row["Version"]
        if query in data and version in data[query]:
            data[query][version][int(row["Threads"])] = float(
                row["Speedup"].replace(",", ".")
            )

plt.rcParams["font.family"] = "DejaVu Sans"

for query in queries:
    fig, ax = plt.subplots(figsize=(7, 4.5), layout="constrained")

    for version, label in (
        ("Static", "Ручные потоки"),
        ("Dynamic", "Пул задач, размер 2"),
    ):
        values = [data[query][version][p] for p in threads]
        ax.plot(threads, values, marker="o", label=label)

    ax.plot(
        threads, threads, "--",
        color="gray", label="Идеальное ускорение y = x"
    )

    ax.set_title(f"{query}: ускорение от числа потоков")
    ax.set_xlabel("Число потоков")
    ax.set_ylabel("Ускорение относительно последовательной версии")
    ax.set_xticks(threads)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.legend()

    image = output_dir / f"speedup_{query}.png"
    fig.savefig(image, dpi=180)
    plt.close(fig)
    print(image)

    chunks = (1, 2, 4, 8, 16)
medians = []

for chunk in chunks:
    file = root / f"bench-dynamic-12-chunk{chunk}.txt"
    times = [
        int(line.rsplit("ms=", 1)[1])
        for line in file.read_text(encoding="ascii").splitlines()
        if line.startswith("Q")
    ]
    if len(times) != 28:
        raise ValueError(f"Ожидалось 28 запросов в {file}")

    medians.append(sorted(times[16:21])[2])

fig, ax = plt.subplots(figsize=(7, 4.5), layout="constrained")
ax.plot(chunks, medians, marker="o")
ax.set_xscale("log", base=2)
ax.set_xticks(chunks, labels=[str(chunk) for chunk in chunks])
ax.set_title("Q6: время от размера задачи, 12 потоков")
ax.set_xlabel("Первых рейсов на задачу")
ax.set_ylabel("Медиана времени, мс")
ax.grid(alpha=0.3)

image = output_dir / "chunk_size_Q6.png"
fig.savefig(image, dpi=180)
plt.close(fig)
print(image)

def load_thread_work(filename, expected_version):
    values = []

    with (root / filename).open(encoding="ascii", newline="") as file:
        for version, thread_name, count in csv.reader(file):
            if version != expected_version:
                raise ValueError(f"Неверная версия в {filename}")

            if version == "Static":
                number = int(thread_name) + 1
            else:
                number = int(thread_name.rsplit("-", 1)[1])

            values.append((number, int(count)))

    values.sort()
    if [number for number, _ in values] != list(range(1, 13)):
        raise ValueError(f"Ожидались потоки 1–12 в {filename}")

    counts = [count for _, count in values]
    if sum(counts) != 537313269:
        raise ValueError(f"Сумма маршрутов Q6 не совпала в {filename}")

    return counts


static_work = load_thread_work(
    "static-work-clean.csv", "Static"
)
dynamic_work = load_thread_work(
    "dynamic-work-clean.csv", "Dynamic"
)

fig, axes = plt.subplots(
    1, 2, figsize=(12, 4.5),
    sharey=True, layout="constrained"
)

for ax, title, counts in (
        (axes[0], "Ручные потоки", static_work),
        (axes[1], "Пул задач, размер 2", dynamic_work),
):
    ax.bar(range(1, 13), [count / 1_000_000 for count in counts])
    ax.set_title(title)
    ax.set_xlabel("Поток")
    ax.set_xticks(range(1, 13))
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)

axes[0].set_ylabel("Найденных маршрутов, млн")
fig.suptitle("Q6: работа каждого потока")

image = output_dir / "work_by_thread_Q6.png"
fig.savefig(image, dpi=180)
plt.close(fig)
print(image)