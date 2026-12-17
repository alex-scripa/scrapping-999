"""Local exploratory calculator for apartment-sale asking prices."""
import argparse
import csv
import json
import math
from pathlib import Path

from catboost import CatBoostRegressor

from p02_evaluate_frozen_geography import FROZEN_SHA
from p02_geography_search import DEV_SHA
from p02_lightweight_experiment import digest


ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "runtime/exports/p02-geography-candidate-r1"
DEVELOPMENT = ROOT / "runtime/exports/p02-isolated-search-r1/development.csv"


def bounded(low, high, kind=float):
    def parse(text):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"Допустимый диапазон: {low}–{high}")
        return value
    return parse


def calculate(args):
    manifest_path = MODELS / "manifest.json"
    if digest(manifest_path) != FROZEN_SHA or digest(DEVELOPMENT) != DEV_SHA:
        raise ValueError("Исходные артефакты изменились")
    spec = json.loads(manifest_path.read_text(encoding="utf-8"))["artifacts"]["with_geography"]
    model_path = MODELS / spec["file"]
    if digest(model_path) != spec["sha256"]:
        raise ValueError("Хеш модели не совпадает")
    lat_cell = math.floor(args.latitude * 50)
    lon_cell = math.floor(args.longitude * 50)
    fields = {
        "total_area_m2": args.area, "rooms": args.rooms, "floor": args.floor,
        "floors_total": args.building_floors, "construction_year": None,
        "geo_lat_cell": lat_cell, "geo_lon_cell": lon_cell,
    }
    with DEVELOPMENT.open(encoding="utf-8", newline="") as stream:
        groups = {
            row["group"] for row in csv.DictReader(stream)
            if int(row["geo_lat_cell"]) == lat_cell and int(row["geo_lon_cell"]) == lon_cell
        }
    model = CatBoostRegressor()
    model.load_model(str(model_path))
    inputs = [[fields[key] if fields[key] is not None else math.nan for key in spec["feature_order"]]]
    price = math.exp(float(model.predict(inputs, thread_count=2)[0]))
    if not math.isfinite(price) or price <= 0:
        raise ValueError("Модель вернула недопустимый прогноз")
    result = {
        "тип": "исследовательская оценка цены предложения квартиры",
        "прогноз_EUR": round(price),
        "ориентир_плюс_минус_5_процентов_EUR": [round(price * 0.95), round(price * 1.05)],
        "уверенность": "низкая",
        "почему_низкая_уверенность": [
            "Точность на свежих объектах ещё не подтверждена.",
            "На прежней проверке модель занижала цены дорогих квартир.",
            *([] if groups else ["В этой ячейке нет групп объектов в выборке разработки."]),
        ],
        "групп_объектов_в_этой_ячейке": len(groups),
        "о_диапазоне": "Фиксированный ориентир, вероятность попадания цены в диапазон не измерена.",
    }
    if args.mdl_per_eur is not None:
        result["прогноз_MDL"] = round(price * args.mdl_per_eur)
        result["введённый_курс_MDL_за_EUR"] = args.mdl_per_eur
    return result


def main():
    parser = argparse.ArgumentParser(description="Закрытый локальный калькулятор цены предложения квартиры")
    parser.add_argument("--area", type=bounded(12, 350), required=True)
    parser.add_argument("--rooms", type=bounded(1, 12, int), required=True)
    parser.add_argument("--latitude", type=bounded(45.4, 48.6), required=True)
    parser.add_argument("--longitude", type=bounded(26.5, 30.3), required=True)
    parser.add_argument("--floor", type=bounded(-3, 70, int))
    parser.add_argument("--building-floors", type=bounded(1, 80, int))
    parser.add_argument("--mdl-per-eur", type=bounded(0.01, 1000))
    args = parser.parse_args()
    if args.floor is not None and args.building_floors is not None and args.floor > args.building_floors:
        parser.error("Этаж не может быть выше этажности дома")
    print(json.dumps(calculate(args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
