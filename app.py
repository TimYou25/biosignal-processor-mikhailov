"""
app.py — точка входа веб-сервера (FastAPI).

Запуск:  python app.py
Документация (Swagger): http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
import uvicorn

import config
from signal_processor import process_biosignal

app = FastAPI(
    title="Universal Bio-Signal Processing Server",
    description=(
        "REST API для фильтрации и извлечения параметров физиологических сигналов.\n\n"
        "Вариант 14 (ЭКГ): полосовой фильтр Баттерворта 0.05–100 Гц, "
        "поиск зубцов Q, R, S, T, средние длительности QRS и S-T."
    ),
)


@app.get("/", summary="Проверка, что сервер работает")
def root():
    return {"status": "success", "message": "Сервер работает. Документация: /docs"}


@app.post("/analyze", summary="Обработать загруженный файл сигнала")
async def analyze_signal(
    file: UploadFile = File(..., description="Файл .txt или .csv с отсчетами сигнала (одно число на строку)"),
    fs: float = Query(config.DEFAULT_FS, gt=0, description="Частота дискретизации сигнала в Гц"),
):
    # Валидация расширения файла
    if not file.filename.lower().endswith((".txt", ".csv")):
        raise HTTPException(status_code=400, detail="Неверный формат файла. Разрешены только .txt и .csv")

    try:
        # Чтение файла
        contents = await file.read()
        lines = contents.decode("utf-8-sig").strip().splitlines()
        # Конвертация текстовых строк в массив чисел
        # (берётся первый столбец; допускаются запятая или ; как разделитель)
        raw_signal = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            first = line.replace(";", ",").replace("\t", ",").split(",")[0]
            raw_signal.append(float(first))
        if not raw_signal:
            raise ValueError("Файл пуст или не содержит числовых данных")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка при парсинге файла: {str(e)}")

    # Запуск конвейера обработки биосигналов
    try:
        analysis_result = process_biosignal(raw_signal, fs=fs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Ошибка обработки: {str(e)}")

    return {"status": "success", "fs": fs, **analysis_result}


if __name__ == "__main__":
    uvicorn.run("app:app", host=config.HOST, port=config.PORT, reload=True)
