# Biosignal Processor — вариант 14 (ЭКГ)

REST API сервер на **FastAPI** для фильтрации ЭКГ и расчёта диагностических параметров.

Автор: Михайлов Т.А., группа 3502, СПбГЭТУ «ЛЭТИ», кафедра БТС.

## Вариант 14

| Этап | Реализация |
|---|---|
| Фильтрация | Полосовой фильтр Баттерворта 4-го порядка, полоса **0.05–100 Гц** (форма SOS, двунаправленная фильтрация `sosfiltfilt`, без фазового сдвига) |
| События | Индексы экстремумов **Q, R, S, T** для идеальных кардиоциклов. R — пики `find_peaks`; Q — минимум в окне −80…0 мс от R; S — минимум в окне 0…+80 мс; T — максимум в окне +150…+400 мс |
| Признаки | Средние длительности сегментов **QRS** (S − Q) и **S-T** (T − S) в мс, их СКО, ЧСС |

«Идеальный» кардиоцикл — цикл, у которого все окна поиска целиком лежат внутри записи и окно T не перекрывается со следующим R-пиком.

Все параметры (частоты среза, порядок, окна поиска) — в `config.py`.

## Структура проекта

```
biosignal-processor-mikhailov/
├── .gitignore
├── requirements.txt
├── app.py                  # веб-сервер FastAPI, маршруты и валидация
├── signal_processor.py     # фильтрация, поиск зубцов, расчёт признаков
├── config.py               # параметры варианта
├── README.md
└── test_data/
    ├── raw_signal.txt      # тестовая ЭКГ (5000 отсчётов, 20 с, fs = 250 Гц)
    ├── generate_signal.py  # генератор синтетической ЭКГ
    └── test_client.py      # автотест API + графики
```

## Развёртывание

### 1. Клонирование и переход в ветку разработки
```bash
git clone <ссылка_на_репозиторий>
cd biosignal-processor-mikhailov
git checkout dev
```

### 2. Виртуальное окружение
Windows:
```bash
python -m venv venv
venv\Scripts\activate
```
macOS / Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Установка библиотек
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Запуск сервера
```bash
python app.py
```
Сервер: http://127.0.0.1:8000, документация Swagger: http://127.0.0.1:8000/docs

## Тестирование

### Через Swagger
1. Открыть http://127.0.0.1:8000/docs
2. `POST /analyze` → **Try it out**
3. `fs` = 250, в поле `file` выбрать `test_data/raw_signal.txt`
4. **Execute** — ответ появится в блоке *Response body*

### Автоматический клиент
Во втором окне терминала (сервер должен быть запущен):
```bash
venv\Scripts\activate
python test_data/test_client.py
```
Скрипт проверяет ответ, печатает таблицу сегментов и строит графики (сохраняются в `test_data/result.png`).

## API

`POST /analyze?fs=250`

Тело запроса: `multipart/form-data`, поле `file` — `.txt`/`.csv`, одно число на строку (если столбцов несколько, берётся первый).

### Пример ответа (сокращён)
```json
{
  "status": "success",
  "fs": 250.0,
  "raw_signal": [0.30829, 0.30314, "..."],
  "filtered_signal": [-0.0522, -0.0501, "..."],
  "detected_events": [
    {"Q": 115, "R": 125, "S": 134, "T": 201},
    "..."
  ],
  "calculated_features": {
    "mean_amplitude": -0.0023,
    "std_amplitude": 0.2265,
    "cycles_analyzed": 23,
    "mean_QRS_ms": 72.3,
    "std_QRS_ms": 3.3,
    "mean_ST_ms": 263.7,
    "std_ST_ms": 9.4,
    "heart_rate_bpm": 71.9,
    "segments_table": [
      {"segment": "QRS", "mean_ms": 72.3, "std_ms": 3.3},
      {"segment": "S-T", "mean_ms": 263.7, "std_ms": 9.4}
    ]
  }
}
```

### Ошибки (код 400)
- файл не `.txt`/`.csv`;
- в файле нет чисел;
- `fs` ≤ 200 Гц (верхняя частота среза 100 Гц должна быть меньше fs/2);
- запись слишком короткая для фильтрации.
