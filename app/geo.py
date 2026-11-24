"""Czech district boundaries for the default-rate map.

The GeoJSON in app/assets/ is a simplified copy of `okresy.json` from
https://github.com/siwekm/czech-geojson (CC-BY-4.0). Rebuild it with:
    python -m app.geo path/to/okresy.json
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

GEOJSON = Path(__file__).parent / "assets" / "cz_districts.geojson"


def district_key(name: str) -> str:
    """Join key that matches Berka spellings ('Jablonec n. Nisou', 'Hl.m. Praha')
    with the official names ('Jablonec nad Nisou', 'území Hlavního města Prahy')."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    if s.startswith("hl.m") or "hlavniho mesta" in s:
        return "praha"
    s = s.replace(" n. ", " nad ")
    return re.sub(r"[^a-z]", "", s)


def _simplify(points, tol):
    """Ramer-Douglas-Peucker on a closed ring (split in two halves: a ring's ends coincide)."""
    if len(points) < 9:
        return points
    mid = len(points) // 2
    out = _rdp(points[: mid + 1], tol)[:-1] + _rdp(points[mid:], tol)
    return out if len(out) >= 4 else points


def _rdp(points, tol):
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        norm = (dx * dx + dy * dy) ** 0.5 or 1e-12
        best, idx = 0.0, None
        for i in range(a + 1, b):
            x0, y0 = points[i]
            d = abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / norm
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [[round(x, 4), round(y, 4)] for (x, y), k in zip(points, keep) if k]


def _signed_area(ring) -> float:
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1])) / 2


def _wind(poly):
    """Plotly draws with d3-geo, which needs clockwise exterior rings (the reverse of RFC 7946);
    with the wrong order a district is drawn as 'the whole globe minus the district'."""
    out = []
    for k, ring in enumerate(poly):
        ccw = _signed_area(ring) > 0
        out.append(ring[::-1] if (ccw if k == 0 else not ccw) else ring)
    return out


def build(src: Path, tol: float = 0.003) -> None:
    g = json.loads(src.read_text(encoding="utf-8"))
    feats = []
    for f in g["features"]:
        geom = f["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        polys = [_wind([_simplify(ring, tol) for ring in poly]) for poly in polys]
        feats.append({"type": "Feature", "id": district_key(f["name"]),
                      "properties": {"name": f["name"]},
                      "geometry": {"type": "MultiPolygon", "coordinates": polys}})
    GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    GEOJSON.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(f"{len(feats)} districts -> {GEOJSON} ({GEOJSON.stat().st_size / 1024:.0f} KB)")


def load() -> dict:
    return json.loads(GEOJSON.read_text())


if __name__ == "__main__":
    build(Path(sys.argv[1]))
