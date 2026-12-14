import subprocess
import time
import statistics
import csv
import sys
import re
from pathlib import Path

import matplotlib.pyplot as plt


# Настройки эксперимента
BASE_DIR = Path(__file__).resolve().parent
PARTITIONS = [1, 2, 4, 8]
LEVELS = [1, 2]
REPEATS = 3
MAP_WORKERS = 4

results = {1: [], 2: []}
shuffle_counts = {}


def run_experiment(level, partitions):
    command = [
        sys.executable,
        "-X", "utf8",
        "harness.py",
        "--level", str(level),
        "--partitions", str(partitions),
        "--map-workers", str(MAP_WORKERS),
        "--seed", "404",
        "--cmd",
        "java",
        "-cp",
        "student-java/out",
        "Main"
    ]

    start = time.perf_counter()

    process = subprocess.run(
        command,
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    end = time.perf_counter()

    if process.returncode != 0 or "PASS" not in process.stdout:
        print(process.stdout)
        print(process.stderr)
        raise RuntimeError("Ошибка выполнения эксперимента")

    match = re.search(r"shuffle=(\d+)", process.stdout)

    if not match:
        raise RuntimeError("Не удалось получить shuffle")

    shuffle = int(match.group(1))

    return end - start, shuffle


# Проведение экспериментов
with open(
        BASE_DIR / "results.csv",
        "w",
        newline="",
        encoding="utf-8-sig"
) as file:

    writer = csv.writer(file, delimiter=";")

    writer.writerow([
        "Level",
        "Partitions",
        "Run 1",
        "Run 2",
        "Run 3",
        "Average",
        "Shuffle"
    ])

    for level in LEVELS:

        print(f"\n===== LEVEL {level} =====")

        for partitions in PARTITIONS:

            times = []

            print(f"\nКоличество партиций: {partitions}")

            for attempt in range(REPEATS):

                elapsed, shuffle = run_experiment(
                    level, partitions
                )

                times.append(elapsed)

                print(
                    f"Запуск {attempt + 1}: "
                    f"{elapsed:.4f} сек."
                )

            average = statistics.mean(times)

            results[level].append(average)

            if partitions == 4:
                shuffle_counts[level] = shuffle

            print(f"Среднее время: {average:.4f} сек.")
            print(f"Shuffle: {shuffle}")

            writer.writerow([
                level,
                partitions,
                *[round(t, 4) for t in times],
                round(average, 4),
                shuffle
            ])

            file.flush()


# Дополнительный запуск для второго графика
print("\n===== LEVEL 4 =====")

_, shuffle_counts[4] = run_experiment(4, 4)

print(f"Shuffle: {shuffle_counts[4]}")


# График 1. Масштабируемость
plt.figure(figsize=(10, 6))

plt.plot(
    PARTITIONS,
    results[1],
    marker="o",
    linewidth=2.5,
    markersize=8,
    color="#2563EB",
    label="Level 1 — без Combiner"
)

plt.plot(
    PARTITIONS,
    results[2],
    marker="s",
    linewidth=2.5,
    markersize=8,
    color="#16A34A",
    label="Level 2 — с Combiner"
)

for level in LEVELS:
    for x, y in zip(PARTITIONS, results[level]):
        plt.annotate(
            f"{y:.3f}",
            (x, y),
            textcoords="offset points",
            xytext=(0, 10),
            ha="center",
            fontsize=10
        )

plt.title(
    "Зависимость времени выполнения от числа партиций",
    fontsize=15
)

plt.xlabel("Количество партиций", fontsize=12)
plt.ylabel("Среднее время выполнения, сек.", fontsize=12)

plt.xticks(PARTITIONS)
plt.ylim(bottom=0, top=max(results[1] + results[2]) * 1.2)
plt.grid(True, linestyle="--", alpha=0.5)
plt.legend(fontsize=11)

plt.tight_layout()

plt.savefig(
    BASE_DIR / "scalability.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()


# График 2. Количество записей Shuffle
plt.figure(figsize=(10, 6))

labels = ["Level 1", "Level 2", "Level 4"]

values = [
    shuffle_counts[1],
    shuffle_counts[2],
    shuffle_counts[4]
]

colors = ["#2563EB", "#16A34A", "#F59E0B"]

bars = plt.bar(
    labels,
    values,
    color=colors,
    width=0.55
)

for bar in bars:
    height = bar.get_height()

    plt.text(
        bar.get_x() + bar.get_width() / 2,
        height + max(values) * 0.015,
        f"{int(height)}",
        ha="center",
        fontsize=12,
        fontweight="bold"
    )

plt.title(
    "Количество записей в журнале Shuffle",
    fontsize=15
)

plt.xlabel("Уровень лабораторной работы", fontsize=12)
plt.ylabel("Количество записей", fontsize=12)

plt.ylim(0, max(values) * 1.15)
plt.grid(axis="y", linestyle="--", alpha=0.5)

plt.tight_layout()

plt.savefig(
    BASE_DIR / "shuffle.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()


# Итоговые результаты
print("\n===== ИТОГОВЫЕ РЕЗУЛЬТАТЫ =====")

print("\nPartitions | Level 1 | Level 2 | Ускорение")

for i, p in enumerate(PARTITIONS):

    t1 = results[1][i]
    t2 = results[2][i]

    speedup = t1 / t2

    print(
        f"{p:^10} | "
        f"{t1:^7.4f} | "
        f"{t2:^7.4f} | "
        f"{speedup:.2f}x"
    )

compression = shuffle_counts[1] / shuffle_counts[2]

print(f"\nСокращение Shuffle: {compression:.2f} раза")

print("\nЭксперименты завершены!")
print("Созданы файлы:")
print("1. results.csv")
print("2. scalability.png")
print("3. shuffle.png")