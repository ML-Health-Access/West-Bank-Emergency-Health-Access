"""Build the small context file that the GIS map draws under every scenario.

Offline tool: needs shapely (see requirements-gis-tools.txt). The app only reads the result.
Run from the repository root: ``python scripts/build_map_context.py``.

* The West Bank outline is the union of the GeoMOLG Areas A/B/C polygons.
* Governorate borders come from 2017 census community polygons grouped by the governorate of
  the localities they contain. They are approximate and for orientation only.
"""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from shapely import STRtree, line_merge, make_valid, set_precision
from shapely.geometry import MultiLineString, Point, Polygon, mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src/emergency_health_access/ui/map_files/map_context.json"
CENTRES = {"Nablus", "Hebron", "Ramallah", "Jenin", "Tulkarm", "Qalqiliya", "Jericho", "Tubas",
           "Salfit", "Bethlehem", "East Jerusalem"}
WORLD = [(-180, -85), (180, -85), (180, 85), (-180, 85)]


def polygons(name):
    path = ROOT / "data/raw/geomolg" / name
    features = json.loads(path.read_text(encoding="utf-8-sig"))["features"]
    return [make_valid(shape(feature["geometry"])) for feature in features]


def largest(geometry):
    return max(getattr(geometry, "geoms", [geometry]), key=lambda part: part.area)


def rounded(geometry):
    return json.loads(json.dumps(mapping(set_precision(geometry, 0.00001))))


def feature(geometry, **properties):
    return {"type": "Feature", "properties": properties, "geometry": rounded(geometry)}


def main():
    with (ROOT / "data/catalogues/locality_centroids.csv").open(encoding="utf-8-sig", newline="") as handle:
        places = list(csv.DictReader(handle))
    points = [Point(float(row["longitude"]), float(row["latitude"])) for row in places]
    tree = STRtree(points)

    outline = Polygon(largest(unary_union(polygons("West_Bank_Areas_A_B_C_Current_GeoMOLG.geojson")))
                      .exterior).buffer(0.003).buffer(-0.006).buffer(0.003).simplify(0.0012)

    groups = defaultdict(list)
    for area in polygons("Palestine_Community_Census_Boundaries_2017_GeoMOLG.geojson"):
        if area.centroid.x < 34.8:  # Gaza Strip communities are outside this project.
            continue
        inside = Counter(places[i]["governorate"] for i in tree.query(area, predicate="contains"))
        name = (inside.most_common(1)[0][0] if inside
                else places[tree.nearest(area.representative_point())]["governorate"])
        groups[name].append(area)
    names = sorted(groups)
    # Snap to a coarse grid, close slivers and remove overlaps so neighbours share one border.
    taken, merged = Polygon(), []
    for name in names:
        area = unary_union([set_precision(part, 0.0002) for part in groups[name]])
        area = area.buffer(0.002, join_style="mitre").buffer(-0.002, join_style="mitre")
        area = largest(set_precision(area.intersection(outline).difference(taken), 0.0002))
        taken = unary_union([taken, area])
        merged.append(Polygon(area.exterior))
    borders = line_merge(unary_union([
        first.boundary.intersection(second.buffer(0.0015))
        for i, first in enumerate(merged) for second in merged[i + 1:]
    ])).simplify(0.0015)
    borders = MultiLineString([line for line in getattr(borders, "geoms", [borders]) if line.length > 0.01])

    context = {
        "note": "Orientation only. Governorate borders are approximate and derived from 2017 census communities.",
        "sources": ["GeoMOLG Areas A/B/C", "GeoMOLG community census boundaries 2017",
                    "PRCS GIS communities with PCBS 2017 population"],
        "outline": feature(outline),
        "outside": feature(Polygon(WORLD, [outline.exterior.coords])),
        "governorate_borders": feature(borders),
        "governorate_labels": {"type": "FeatureCollection", "features": [
            feature(area.representative_point(), name=name) for name, area in zip(names, merged)]},
        "places": {"type": "FeatureCollection", "features": [
            {"type": "Feature",
             "properties": {"name": row["community_name_en"],
                            "population": int(row["population_2017"]) if row["population_2017"].isdigit() else 0,
                            "centre": row["community_name_en"] in CENTRES},
             "geometry": {"type": "Point", "coordinates": [round(point.x, 5), round(point.y, 5)]}}
            for row, point in zip(places, points) if row["community_name_en"].casefold() != "unknown"]},
    }
    OUTPUT.write_text(json.dumps(context, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{OUTPUT.relative_to(ROOT)}: {OUTPUT.stat().st_size / 1024:.0f} KB, {len(names)} governorates, "
          f"{len(context['places']['features'])} places")


if __name__ == "__main__":
    main()
