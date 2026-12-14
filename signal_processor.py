"""
signal_processor.py — ядро обработки ЭКГ (вариант 14).

Здесь только «чистые» вычислительные функции: FastAPI/Flask сюда
НЕ импортируются.

Вариант 14:
  * Фильтрация: полосовой фильтр Баттерворта 0.05–100 Гц.
  * События:    индексы экстремумов Q, R, S, T для идеальных кардиоциклов
                (поиск в физиологических временных окнах вокруг R-пика).
  * Признаки:   средние длительности QRS и S-T в миллисекундах.
"""

import numpy as np
from scipy.signal import butter, sosfiltfilt, find_peaks

import config


# ----------------------------------------------------------------------
# Этап 1. Фильтрация
# ----------------------------------------------------------------------
def filter_signal(raw_data: np.ndarray, fs: float, **kwargs) -> np.ndarray:
    """Полосовой фильтр Баттерворта (по умолчанию 0.05–100 Гц, 4-й порядок).

    Используется форма SOS (каскад секций 2-го порядка): при очень низкой
    нижней частоте 0.05 Гц обычная форма (b, a) численно неустойчива.
    sosfiltfilt фильтрует сигнал вперёд и назад, поэтому нет фазового
    сдвига — зубцы остаются на своих местах.
    """
    lowcut = kwargs.get("lowcut", config.FILTER_LOWCUT)
    highcut = kwargs.get("highcut", config.FILTER_HIGHCUT)
    order = kwargs.get("order", config.FILTER_ORDER)

    nyquist = fs / 2.0
    if highcut >= nyquist:
        raise ValueError(
            f"Верхняя частота среза {highcut} Гц должна быть меньше половины "
            f"частоты дискретизации ({nyquist} Гц). Увеличьте fs."
        )

    sos = butter(order, [lowcut, highcut], btype="bandpass", fs=fs, output="sos")

    # Для очень коротких записей фильтр с двойным проходом применить нельзя
    try:
        filtered_data = sosfiltfilt(sos, raw_data)
    except ValueError:
        raise ValueError("Сигнал слишком короткий для фильтрации (нужно хотя бы несколько секунд записи).")

    return filtered_data


# ----------------------------------------------------------------------
# Этап 2. Поиск событий
# ----------------------------------------------------------------------
def _ms_to_samples(ms: float, fs: float) -> int:
    """Перевод миллисекунд в количество отсчётов."""
    return int(round(ms * fs / 1000.0))


def detect_r_peaks(filtered_data: np.ndarray, fs: float) -> np.ndarray:
    """Поиск R-пиков: самые высокие острые пики сигнала."""
    baseline = np.median(filtered_data)
    top = np.percentile(filtered_data, 99)
    height = baseline + config.R_HEIGHT_FRACTION * (top - baseline)
    distance = max(1, int(config.R_MIN_DISTANCE_S * fs))

    peaks, _ = find_peaks(filtered_data, height=height, distance=distance)
    return peaks


def detect_events(filtered_data: np.ndarray, fs: float, **kwargs) -> list:
    """Индексы экстремумов Q, R, S, T для каждого «идеального» кардиоцикла.

    Для каждого R-пика:
      Q — минимум в окне [R−80 мс; R]
      S — минимум в окне [R; R+80 мс]
      T — максимум в окне [R+150 мс; R+400 мс]
    «Идеальный» кардиоцикл — тот, у которого все окна целиком помещаются
    в запись, а окно T не заходит на следующий R-пик. Остальные циклы
    (обрезанные по краям записи, слишком частые) отбрасываются.

    Возвращает список словарей: [{"Q": i, "R": i, "S": i, "T": i}, ...]
    """
    n = len(filtered_data)
    r_peaks = detect_r_peaks(filtered_data, fs)

    q_lo, q_hi = (_ms_to_samples(v, fs) for v in config.Q_WINDOW_MS)
    s_lo, s_hi = (_ms_to_samples(v, fs) for v in config.S_WINDOW_MS)
    t_lo, t_hi = (_ms_to_samples(v, fs) for v in config.T_WINDOW_MS)

    events = []
    for k, r in enumerate(r_peaks):
        r = int(r)
        # Окна должны помещаться в запись
        if r + q_lo < 0 or r + t_hi >= n:
            continue
        # Окно T не должно заходить на следующий R-пик
        if k + 1 < len(r_peaks) and r + t_hi >= r_peaks[k + 1] + q_lo:
            continue

        q_seg = filtered_data[r + q_lo: r + q_hi + 1]
        s_seg = filtered_data[r + s_lo: r + s_hi + 1]
        t_seg = filtered_data[r + t_lo: r + t_hi + 1]

        q = r + q_lo + int(np.argmin(q_seg))
        s = r + s_lo + int(np.argmin(s_seg))
        t = r + t_lo + int(np.argmax(t_seg))

        events.append({"Q": q, "R": r, "S": s, "T": t})

    return events


# ----------------------------------------------------------------------
# Этап 3. Расчёт признаков
# ----------------------------------------------------------------------
def extract_features(filtered_data: np.ndarray, event_indices: list, fs: float) -> dict:
    """Средние длительности сегментов (в миллисекундах).

    QRS = S − Q  (от вершины Q до вершины S)
    S-T = T − S  (от вершины S до вершины T)
    Длительности измеряются между найденными экстремумами зубцов.
    """
    features = {
        "mean_amplitude": float(np.mean(filtered_data)),
        "std_amplitude": float(np.std(filtered_data)),
        "cycles_analyzed": len(event_indices),
    }

    if not event_indices:
        features["mean_QRS_ms"] = None
        features["mean_ST_ms"] = None
        features["heart_rate_bpm"] = None
        return features

    to_ms = 1000.0 / fs
    qrs = np.array([(e["S"] - e["Q"]) * to_ms for e in event_indices])
    st = np.array([(e["T"] - e["S"]) * to_ms for e in event_indices])

    features["mean_QRS_ms"] = round(float(np.mean(qrs)), 1)
    features["std_QRS_ms"] = round(float(np.std(qrs)), 1)
    features["mean_ST_ms"] = round(float(np.mean(st)), 1)
    features["std_ST_ms"] = round(float(np.std(st)), 1)

    # Дополнительно: ЧСС по найденным R-пикам
    r = np.array([e["R"] for e in event_indices])
    if len(r) > 1:
        rr_s = np.diff(r) / fs
        features["heart_rate_bpm"] = round(float(60.0 / np.mean(rr_s)), 1)
    else:
        features["heart_rate_bpm"] = None

    # Итоговая таблица сегментов (то, что требует вариант)
    features["segments_table"] = [
        {"segment": "QRS", "mean_ms": features["mean_QRS_ms"], "std_ms": features["std_QRS_ms"]},
        {"segment": "S-T", "mean_ms": features["mean_ST_ms"], "std_ms": features["std_ST_ms"]},
    ]
    return features


# ----------------------------------------------------------------------
# Конвейер
# ----------------------------------------------------------------------
def process_biosignal(raw_signal_list: list, fs: float = config.DEFAULT_FS) -> dict:
    """Центральная функция управления конвейером обработки."""
    raw_np = np.array(raw_signal_list, dtype=float)

    # Этап 1: Очистка от шумов
    filtered_np = filter_signal(raw_np, fs)
    # Этап 2: Поиск событий
    events = detect_events(filtered_np, fs)
    # Этап 3: Расчёт признаков
    features = extract_features(filtered_np, events, fs)

    return {
        "raw_signal": raw_np.tolist(),
        "filtered_signal": filtered_np.tolist(),
        "detected_events": events,
        "calculated_features": features,
    }
