"""Pasa la tabla limpia y el mapa a archivos .js, para que la página abra con doble clic y sin servidor."""
from __future__ import annotations

import json
from pathlib import Path

from calculo import leer

RAIZ = Path(__file__).resolve().parent.parent

# Latitud y longitud aproximadas de la ciudad de cada fábrica. La primera coincidencia gana.
FABRICAS = [
    ("Unit VII", 16.8, 78.1), ("Aurobindo", 17.4, 78.5), ("Nashik", 20.0, 73.8), ("unit 5", 16.8, 78.1), ("Hyderabad", 17.4, 78.5), ("Verna", 15.35, 73.95),
    ("Kurkumbh", 18.4, 74.5), ("Patalganga", 18.9, 73.2), ("A-42 MIDC", 18.9, 73.2), ("Goa", 15.4, 74.0), ("Strides", 12.97, 77.6), ("Alere", 35.8, 139.9),
    ("Inverness Japan", 35.8, 139.9), ("Trinity", 53.2, -6.1), ("Ludwigshafen", 49.5, 8.4), ("Logis. UK", 51.4, 0.75), ("Meymac", 45.5, 2.2),
    ("Port Elizabeth", -33.96, 25.6), ("Chembio", 40.8, -73.0), ("Haarlem", 52.4, 4.6), ("Korea", 37.3, 127.1), ("Shanghai", 31.2, 121.5), ("Emcure", 18.6, 73.7),
    ("Mississauga", 43.6, -79.6), ("Latina", 41.5, 12.9), ("Basel", 47.56, 7.6), ("Thailand", 13.75, 100.5), ("Paonta", 30.4, 77.6), ("Bio-Rad", 48.8, 2.2),
    ("GSK Ware", 51.8, 0.0), ("Wiesbaden", 50.08, 8.2), ("Oranienburg", 52.75, 13.2), ("(Abbott) France", 48.75, 2.3), ("Anagni", 41.7, 13.15), ("H-12", 19.9, 75.3),
    ("Midrand", -26.0, 28.1), ("Cape Town", -33.9, 18.5), ("Madrid", 40.4, -3.7), ("Evansville", 37.97, -87.6), ("Premier Med", 20.3, 72.8), ("Aranda", 41.7, -3.7),
    ("Koropi", 37.9, 23.9), ("Orasure", 40.6, -75.4), ("Ingelheim, Germany", 49.97, 8.06), ("Elkton", 38.4, -78.6), ("Shasun", 11.7, 79.8), ("Inverness USA", 42.4, -71.1),
    ("Manati", 18.4, -66.5), ("Suffern", 41.1, -74.15), ("Hosur", 12.7, 77.8), ("Brown & Burk", 12.7, 77.8), ("Daman", 20.4, 72.85), ("P'burg", 27.8, -82.65),
    ("Crawley", 51.1, -0.2), ("Roxane", 39.96, -83.0), ("Novartis Pharma AG", 47.56, 7.6), ("bioLytical", 49.17, -123.1), ("Dadra", 20.3, 73.0), ("Patheon", 43.6, -79.6),
    ("Poznan", 52.4, 16.9), ("Human", 50.08, 8.2), ("Ranbaxy Fine", 28.6, 77.2), ("Granville", -33.86, 151.0), ("EY Lab", 37.56, -122.3), ("Malur", 13.0, 77.9),
    ("Abbott) Japan", 35.7, 139.7), ("Ortho", 18.25, -66.0), ("Guilin", 25.27, 110.3), ("Gland", 17.4, 78.5), ("OMEGA", 56.15, -3.8), ("ORGENICS", 31.88, 34.74),
    ("Weifa", 59.9, 10.75), ("North Chicago", 42.3, -87.85), ("Cyprus", 34.7, 33.0), (", CY", 34.7, 33.0), ("Barnard", 54.5, -1.9), ("Access", 40.5, -74.5),
    ("Wadhwan", 22.7, 71.7), ("MedMira", 44.65, -63.6)]


def main() -> None:
    filas = leer()
    d = {"base": min(f["fc"] for f in filas if f["fc"]) - 2000}
    for k in ("prov", "prod", "cat", "ori", "dst", "modo", "tipo"):
        lista = sorted({f[k] for f in filas})
        pos = {x: i for i, x in enumerate(lista)}
        d[k] = {"lista": lista, "i": [pos[f[k]] for f in filas]}
    for k in ("fp", "fc", "fe"):
        d[k] = [None if f[k] is None else f[k] - d["base"] for f in filas]
    d["q"] = [int(f["q"]) for f in filas]
    for k in ("v", "kg", "fl"):
        d[k] = [None if f[k] is None else (int(f[k]) if f[k] == int(f[k]) else round(f[k], 2)) for f in filas]
    coord, sin = {}, []
    for o in d["ori"]["lista"]:
        c = next(((la, lo) for t, la, lo in FABRICAS if t in o), None)
        coord[o] = c
        if not c:
            sin.append(o)
    d["fabricas"] = {k: v for k, v in coord.items() if v}
    d["calidad"] = json.loads((RAIZ / "datos" / "limpio" / "calidad.json").read_text(encoding="utf-8"))
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    (RAIZ / "app" / "datos.js").write_text("window.DATOS=" + j(d) + ";\n", encoding="utf-8")
    mapa = RAIZ / "app" / "mundo.json"
    if mapa.exists():
        (RAIZ / "app" / "mundo.js").write_text("/* Natural Earth 1:110m (dominio público), en el formato de world-atlas */\nwindow.MUNDO=" + mapa.read_text(encoding="utf-8").strip() + ";\n", encoding="utf-8")
        mapa.unlink()
    print("datos.js", (RAIZ / "app" / "datos.js").stat().st_size // 1024, "KB | fábricas sin ubicar:", sin)


if __name__ == "__main__":
    main()
