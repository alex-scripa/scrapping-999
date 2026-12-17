"""Импорт выбранных POI из локального OSM PBF в PostgreSQL без сетевых API OSM.

Требуются osmium и psycopg. Импорт атомарен: при ошибке действующая выборка остаётся.
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path


def categories(tags) -> tuple[str, ...]:
    """Узкий список инфраструктуры; прочие OSM-теги не сохраняются."""
    result = []
    amenity = tags.get("amenity")
    if amenity == "school":
        result.append("SCHOOL")
    if amenity == "kindergarten":
        result.append("KINDERGARTEN")
    if amenity == "pharmacy":
        result.append("PHARMACY")
    if amenity in {"hospital", "clinic", "doctors"}:
        result.append("HEALTHCARE")
    if tags.get("shop") == "supermarket":
        result.append("SUPERMARKET")
    if tags.get("leisure") == "park":
        result.append("PARK")
    if (tags.get("highway") == "bus_stop"
            or tags.get("public_transport") in {"platform", "station", "stop_position"}
            or tags.get("railway") in {"station", "halt", "tram_stop"}):
        result.append("TRANSPORT")
    return tuple(result)


def representative_coordinate(obj):
    """Для площадных POI — среднее вершин внешнего контура, для линии — среднее узлов."""
    if obj.is_node():
        return obj.lat, obj.lon
    if obj.is_area():
        points = []
        for ring in obj.outer_rings():
            points.extend((node.lat, node.lon) for node in ring if node.location.valid())
    elif obj.is_way() and not obj.is_closed():
        points = [(node.lat, node.lon) for node in obj.nodes if node.location.valid()]
    else:
        return None
    if not points:
        return None
    return sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)


def osm_identity(obj):
    if obj.is_node():
        return "NODE", obj.id
    if obj.is_area():
        return ("WAY" if obj.from_way() else "RELATION"), obj.orig_id()
    if obj.is_way() and not obj.is_closed():
        return "WAY", obj.id
    return None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def import_pois(path: Path) -> int:
    import osmium
    import psycopg

    if not path.is_file():
        raise FileNotFoundError(path)
    dataset_sha = sha256(path)
    connection = psycopg.connect(
        host=os.environ.get("PGHOST", "localhost"),
        port=os.environ.get("PGPORT", "5432"),
        dbname=os.environ.get("PGDATABASE", "scrapping999"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ["PGPASSWORD"],
    )
    with connection:
        with connection.cursor() as cursor:
            cursor.execute("CREATE TEMP TABLE osm_poi_stage (LIKE osm_poi INCLUDING ALL) ON COMMIT DROP")
            count = 0
            with cursor.copy("""
                    COPY osm_poi_stage (osm_type, osm_id, category, latitude, longitude)
                    FROM STDIN
                    """) as copy:
                # .with_areas() обрабатывает узлы, замкнутые способы и мультиполигоны.
                for obj in osmium.FileProcessor(str(path)).with_areas():
                    selected = categories(obj.tags)
                    if not selected:
                        continue
                    identity = osm_identity(obj)
                    if identity is None:
                        continue
                    point = representative_coordinate(obj)
                    if point is None or not (45 <= point[0] <= 49 and 26 <= point[1] <= 31):
                        continue
                    for category in selected:
                        copy.write_row((*identity, category, round(point[0], 7), round(point[1], 7)))
                        count += 1
            if count == 0:
                raise ValueError("В PBF не найдены поддерживаемые объекты инфраструктуры Молдовы")
            cursor.execute("TRUNCATE osm_poi")
            cursor.execute("INSERT INTO osm_poi SELECT * FROM osm_poi_stage")
            cursor.execute("""
                    INSERT INTO osm_poi_dataset (sha256, source_file, imported_at, poi_count)
                    VALUES (%s, %s, CURRENT_TIMESTAMP, %s)
                    ON CONFLICT (sha256) DO UPDATE SET imported_at = EXCLUDED.imported_at,
                                                       poi_count = EXCLUDED.poi_count
                    """, (dataset_sha, path.name, count))
    connection.close()
    return count


def main():
    parser = argparse.ArgumentParser(description="Импорт POI из локального файла Moldova OSM PBF")
    parser.add_argument("pbf", type=Path, help="Путь к moldova-latest.osm.pbf")
    args = parser.parse_args()
    print(f"Импортировано {import_pois(args.pbf)} POI из {args.pbf.name}")


if __name__ == "__main__":
    main()
