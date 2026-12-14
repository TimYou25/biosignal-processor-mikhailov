"""
generate_signal.py — генерация синтетической ЭКГ для тестов.

Каждый кардиоцикл собирается из гауссовых «бугорков» (зубцы P, Q, R, S, T),
затем добавляются медленный дрейф изолинии и случайный шум.
Результат: test_data/raw_signal.txt (одно число на строку, fs = 250 Гц).

Запуск:  python test_data/generate_signal.py
"""

from pathlib import Path
import numpy as np

FS = 250.0          # частота дискретизации, Гц
DURATION_S = 20.0   # длительность записи, с
HR_BPM = 72.0       # средняя ЧСС, уд/мин
SEED = 14           # номер варианта — для воспроизводимости

# (смещение от R в секундах, амплитуда в мВ, ширина в секундах)
WAVES = {
    "P": (-0.20, 0.15, 0.025),
    "Q": (-0.035, -0.15, 0.010),
    "R": (0.0, 1.20, 0.012),
    "S": (0.035, -0.25, 0.010),
    "T": (0.30, 0.35, 0.045),
}


def generate_ecg(fs=FS, duration=DURATION_S, hr=HR_BPM, seed=SEED):
    rng = np.random.default_rng(seed)
    t = np.arange(0, duration, 1.0 / fs)
    ecg = np.zeros_like(t)

    rr_mean = 60.0 / hr
    r_time = 0.5
    while r_time < duration:
        for offset, amp, width in WAVES.values():
            ecg += amp * np.exp(-((t - (r_time + offset)) ** 2) / (2 * width ** 2))
        r_time += rr_mean * (1 + 0.04 * rng.standard_normal())  # лёгкая вариабельность ритма

    drift = 0.3 + 0.2 * np.sin(2 * np.pi * 0.02 * t)   # очень медленный дрейф + смещение
    noise = 0.02 * rng.standard_normal(len(t))          # мелкий шум
    return ecg + drift + noise


if __name__ == "__main__":
    signal = generate_ecg()
    out = Path(__file__).parent / "raw_signal.txt"
    np.savetxt(out, signal, fmt="%.5f")
    print(f"Сохранено {len(signal)} отсчётов ({DURATION_S} с при {FS} Гц) в {out}")
