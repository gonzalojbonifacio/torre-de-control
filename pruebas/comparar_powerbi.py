"""Compara lo que calcula Power BI con lo que calcula calculo.py. Lo llama comparar_powerbi.ps1."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "codigo"))
sys.stdout.reconfigure(encoding="utf-8")
from calculo import SIN_COSTA, barco, consolidar, envios, leer, precios, resumen, stock, tanteador, tarifarios  # noqa: E402

RES, ESPERA, TARIFA, STOCK, NOTAS, SIMU, EXTREMO, LUGARES = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
anio = int(sys.argv[2]) if len(sys.argv) > 2 else 0
bien = mal = 0


def ver(nombre, esperado, powerbi, tol=1e-6, vacio_es_cero=False):
    global bien, mal
    if vacio_es_cero:  # sin barcos comparables Power BI deja vacío donde Python pone 0
        powerbi = [0 if x is None else x for x in powerbi]
    igual = len(esperado) == len(powerbi) and all(
        x == y if isinstance(x, str) or x is None or y is None else math.isclose(x, y, rel_tol=tol, abs_tol=1e-6) for x, y in zip(esperado, powerbi))
    bien, mal = bien + igual, mal + (not igual)
    if not igual and mal < 15:
        print("MAL", nombre, "\n  Python  ", esperado, "\n  Power BI", powerbi)


filas = leer()
if anio:  # la planilla de ejemplo trae las entregas de un solo año
    from datetime import date, timedelta
    desde = date(1970, 1, 1)
    filas = [f for f in filas if (desde + timedelta(days=f["fe"])).year == anio]

r = resumen(filas)
ver("resumen", [r[k] for k in ("n", "valor", "destinos", "proveedores", "productos", "tarde", "exacto", "plazo_med", "flete", "flete_valor", "usd_kg")], RES[0])

E = envios(filas)
T = tarifarios(E)
minimo, maximo = (T["Barco"]["puntos"][0][0], T["Barco"]["max"]) if "Barco" in T else (1, 0)
for x in ESPERA:
    c = consolidar(E, T, x[0], .2)
    pasan = sum(e["modo"] == "Avión" and e["dst"] not in SIN_COSTA and minimo <= e["kg"] <= maximo for e in c["envios"])
    ver(f"esperar {x[0]} días", [x[0], c["n"], c["despues"], c["espera"], c["neto"], pasan], x, vacio_es_cero=True)
ver("tarifario", [y for m in sorted(T) for p in T[m]["puntos"] for y in p], [y for x in sorted(TARIFA, key=lambda x: (x[0], x[1])) for y in x[1:]])

S = {x["prod"]: x for x in stock(filas)}
ver("productos con stock", sorted(S), sorted(x[0] for x in STOCK))
total, suma, clase = sum(x["gasto"] for x in S.values()), 0, {}
for x in S.values():
    clase[x["prod"]] = "A" if suma < .8 * total else "B" if suma < .95 * total else "C"
    suma += x["gasto"]
for x in STOCK:
    if x[0] in S:
        s = S[x[0]]
        ver("stock de " + x[0], [float(s[k]) for k in ("ss", "rop", "eoq", "capital", "capital", "solo_dem", "gasto")] + [clase[x[0]]], x[1:])

P = {x["prov"]: x for x in tanteador(filas)}
ver("proveedores con nota", sorted(P), sorted(x[0] for x in NOTAS))
for x in NOTAS:
    if x[0] in P:
        p = P[x[0]]
        ver("nota de " + x[0], [p["n"], p["atiempo"], p["plazo"], p["variab"], None if p["precio"] is None else p["precio"] - 1, p["nota"]], x[1:])

c = consolidar(E, T, 21, .2)
b, q = barco(c["envios"], T, 30, .2), precios(filas)["ahorro"]
mejor = max(range(0, 91, 3), key=lambda d: consolidar(E, T, d, .2)["neto"])
anios = (max(f["fe"] for f in filas) - min(f["fe"] for f in filas) + 1) / 365.25
capital, por_demanda, seguridad = sum(x["capital"] for x in S.values()), sum(x["solo_dem"] for x in S.values()), sum(x["ss"] * x["c"] for x in S.values())
ver("simulador", [q, c["neto"] * .7, b["ahorro"] * .35, q * .35, c["neto"] * .7 + b["ahorro"] * .35 + q * .35, mejor, 1 - c["n"] / len(E), anios, capital, capital, 1 - por_demanda / seguridad], SIMU[0][:11], vacio_es_cero=True)
c = consolidar(E, T, 45, .35 / 1.4)
b = barco(c["envios"], T, 30, .35 / 1.4)
ver("simulador con todo al máximo", [c["neto"] * 1.4, b["ahorro"] * 1.4, q * .5, sum(x["capital"] for x in stock(filas, .99, .35, 500, 1.3, 1.5, .5))], EXTREMO[0], vacio_es_cero=True)
ver("destinos sin ubicar en el mapa", [], [x[0] for x in LUGARES if x[1] is None])

print("Títulos:", *SIMU[0][11:], sep="\n  ")
print(f"{bien} controles bien, {mal} mal")
sys.exit(mal > 0)
