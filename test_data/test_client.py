"""
test_client.py — автоматическая проверка API и построение графиков.

1. Отправляет test_data/raw_signal.txt на сервер (POST /analyze).
2. Проверяет ответ.
3. Рисует два графика: исходный и отфильтрованный сигнал
   с отмеченными зубцами Q, R, S, T.

Перед запуском сервер должен работать (python app.py в другом окне).
Запуск:  python test_data/test_client.py
"""

from pathlib import Path
import sys

import numpy as np
import requests
import matplotlib.pyplot as plt

SERVER_URL = "http://127.0.0.1:8000/analyze"
FS = 250.0
DATA_FILE = Path(__file__).parent / "raw_signal.txt"
PLOT_FILE = Path(__file__).parent / "result.png"


def main():
    # ---------- 1. Запрос ----------
    print(f"Отправляю {DATA_FILE.name} на {SERVER_URL} (fs = {FS} Гц)...")
    try:
        with open(DATA_FILE, "rb") as f:
            response = requests.post(
                SERVER_URL,
                params={"fs": FS},
                files={"file": (DATA_FILE.name, f, "text/plain")},
                timeout=30,
            )
    except requests.exceptions.ConnectionError:
        print("ОШИБКА: сервер не отвечает. Запустите его командой  python app.py  в другом окне терминала.")
        sys.exit(1)

    # ---------- 2. Проверки ----------
    assert response.status_code == 200, f"Код ответа {response.status_code}: {response.text}"
    data = response.json()
    assert data["status"] == "success", "Поле status не равно success"
    for key in ("raw_signal", "filtered_signal", "detected_events", "calculated_features"):
        assert key in data, f"В ответе нет поля {key}"
    assert len(data["raw_signal"]) == len(data["filtered_signal"]), "Длины сигналов не совпадают"
    assert len(data["detected_events"]) > 0, "Не найдено ни одного кардиоцикла"
    print("Проверки пройдены.\n")

    features = data["calculated_features"]
    print("Рассчитанные параметры:")
    for k, v in features.items():
        if k != "segments_table":
            print(f"  {k}: {v}")
    print("\nТаблица средних длительностей сегментов:")
    print(f"  {'Сегмент':<8} {'Среднее, мс':>12} {'СКО, мс':>9}")
    for row in features["segments_table"]:
        print(f"  {row['segment']:<8} {row['mean_ms']:>12} {row['std_ms']:>9}")

    # ---------- 3. Графики ----------
    raw = np.array(data["raw_signal"])
    filt = np.array(data["filtered_signal"])
    t = np.arange(len(raw)) / FS
    events = data["detected_events"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

    ax1.plot(t, raw, color="gray", lw=0.8)
    ax1.set_title("Исходный сигнал ЭКГ")
    ax1.set_ylabel("Амплитуда, мВ")
    ax1.grid(alpha=0.3)

    ax2.plot(t, filt, color="black", lw=0.8, label="Отфильтрованный (Баттерворт 0.05–100 Гц)")
    styles = {"Q": ("tab:blue", "v"), "R": ("tab:red", "^"), "S": ("tab:green", "v"), "T": ("tab:orange", "o")}
    for wave, (color, marker) in styles.items():
        idx = np.array([e[wave] for e in events])
        ax2.scatter(idx / FS, filt[idx], color=color, marker=marker, s=40, zorder=3, label=wave)
    ax2.set_title(
        f"Отфильтрованный сигнал с зубцами Q, R, S, T  |  "
        f"QRS = {features['mean_QRS_ms']} мс,  S-T = {features['mean_ST_ms']} мс"
    )
    ax2.set_xlabel("Время, с")
    ax2.set_ylabel("Амплитуда, мВ")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=5, frameon=False)
    ax2.grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(PLOT_FILE, dpi=120)
    print(f"\nГрафик сохранён: {PLOT_FILE}")
    plt.show()


if __name__ == "__main__":
    main()
