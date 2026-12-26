"""Los mismos cálculos que app/calculo.js, escritos aparte para controlar que los dos den igual."""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import NormalDist

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
CERO = date(1970, 1, 1)
DEPOSITO = "Depósito regional"  # lo que sale del depósito propio no es de un proveedor
SIN_COSTA = {"Afganistán", "Botsuana", "Burkina Faso", "Burundi", "Esuatini", "Etiopía", "Kazajistán", "Kirguistán", "Lesoto",
             "Malaui", "Malí", "Ruanda", "Sudán del Sur", "Uganda", "Zambia", "Zimbabue", "Bolivia", "Paraguay"}


def leer(ruta: Path = RAIZ / "datos" / "limpio" / "entregas.csv") -> list[dict]:
    dia = lambda t: (date.fromisoformat(t) - CERO).days if t else None
    num = lambda t: float(t) if t != "" else None
    return [dict(pedido=r["pedido"], envio=r["envio"], prov=r["proveedor"], prod=r["producto"], cat=r["categoria"], ori=r["origen"],
                 dst=r["destino"], modo=r["modo"], tipo=r["tipo"], fp=dia(r["fecha_pedido"]), fc=dia(r["fecha_prometida"]),
                 fe=dia(r["fecha_entrega"]), q=float(r["cantidad"]), v=float(r["valor"]), kg=num(r["peso_kg"]), fl=num(r["flete"]))
            for r in csv.DictReader(ruta.open(encoding="utf-8-sig"))]


def agrupar(filas, clave):
    g = defaultdict(list)
    for f in filas:
        g[clave(f)].append(f)
    return g


def resumen(filas):
    n = len(filas)
    atraso = [f["fe"] - f["fc"] for f in filas if f["fc"] is not None]
    tarde = [a for a in atraso if a > 0]
    plazo = np.array([f["fe"] - f["fp"] for f in filas if f["fp"] is not None])
    con = [f for f in filas if f["fl"] is not None]
    pesados = [f for f in con if f["kg"]]
    return dict(n=n, valor=sum(f["v"] for f in filas), destinos=len({f["dst"] for f in filas}), proveedores=len({f["prov"] for f in filas} - {DEPOSITO}),
                productos=len({f["prod"] for f in filas}), tarde=len(tarde) / len(atraso), exacto=sum(a == 0 for a in atraso) / len(atraso),
                atraso=float(np.mean(tarde)) if tarde else 0.0, flete=sum(f["fl"] for f in con), flete_valor=sum(f["fl"] for f in con) / sum(f["v"] for f in con),
                usd_kg=sum(f["fl"] for f in pesados) / sum(f["kg"] for f in pesados), plazo_n=len(plazo), plazo_med=float(np.median(plazo)),
                plazo_p10=float(np.percentile(plazo, 10)), plazo_p90=float(np.percentile(plazo, 90)), plazo_desv=float(plazo.std()))


CORTES = [0, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 20000, math.inf]


def envios(filas):
    """Un envío es todo lo que un proveedor manda a un destino, por el mismo transporte, el mismo día.

    Los remitos del mismo día se juntan porque muchos tienen idéntico costo por kilo: ya viajaban juntos.
    """
    out = []
    for (dst, modo, prov, fe), l in agrupar(filas, lambda f: (f["dst"], f["modo"], f["prov"], f["fe"])).items():
        l = [f for f in l if f["fl"] is not None and f["kg"] is not None]
        fl, kg = sum(f["fl"] for f in l), sum(f["kg"] for f in l)
        if fl > 0 and kg > 0:
            out.append(dict(dst=dst, modo=modo, prov=prov, fe=fe, fl=fl, kg=kg, v=sum(f["v"] for f in l)))
    return out


def tarifarios(env):
    """USD por kilo según el peso del envío, por transporte: la mediana de cada tramo, sin dejar que suba con el peso."""
    out = {}
    for modo, l in agrupar(env, lambda e: e["modo"]).items():
        puntos = []
        for a, b in zip(CORTES, CORTES[1:]):
            tramo = [e for e in l if a <= e["kg"] < b]
            if len(tramo) >= 8:
                u = float(np.median([e["fl"] / e["kg"] for e in tramo]))
                puntos.append((float(np.median([e["kg"] for e in tramo])), min(u, puntos[-1][1]) if puntos else u, len(tramo)))
        if len(puntos) >= 2:
            out[modo] = dict(puntos=puntos, n=len(l), max=float(np.percentile([e["kg"] for e in l], 99)))
    return out


def tarifa(t, kg):
    """Interpola en escala logarítmica; fuera de lo observado mantiene el valor del extremo."""
    return math.exp(float(np.interp(math.log(kg), [math.log(p[0]) for p in t["puntos"]], [math.log(p[1]) for p in t["puntos"]])))


def consolidar(env, tar, dias, tasa):
    """Junta envíos de igual proveedor, destino y transporte que salen dentro de `dias` días."""
    juntos, espera = [], 0.0
    for (dst, modo, prov), l in agrupar(env, lambda e: (e["dst"], e["modo"], e["prov"])).items():
        t = tar.get(modo)
        l = sorted(l, key=lambda e: e["fe"])
        if not t or dias <= 0:
            juntos += [dict(e, n=1) for e in l]
            continue
        lotes = [[l[0]]]
        for e in l[1:]:
            lote = lotes[-1]
            if e["fe"] - lote[0]["fe"] > dias or sum(x["kg"] for x in lote) + e["kg"] > t["max"]:
                lotes.append([e])
            else:
                lote.append(e)
        for lote in lotes:
            kg, fl, sale = sum(e["kg"] for e in lote), sum(e["fl"] for e in lote), lote[-1]["fe"]
            espera += sum(e["v"] * (sale - e["fe"]) for e in lote) * tasa / 365
            escala = kg * tarifa(t, kg) / sum(e["kg"] * tarifa(t, e["kg"]) for e in lote)
            juntos.append(dict(dst=dst, modo=modo, prov=prov, fe=sale, kg=kg, fl=fl * escala, v=sum(e["v"] for e in lote), n=len(lote)))
    antes, despues = sum(e["fl"] for e in env), sum(e["fl"] for e in juntos)
    return dict(envios=juntos, n=len(juntos), antes=antes, despues=despues, ahorro=antes - despues, espera=espera, neto=antes - despues - espera)


def barco(juntos, tar, extra, tasa):
    """Lo que se ahorra si los envíos por avión que pueden ir por mar van en barco."""
    a, o = tar.get("Avión"), tar.get("Barco")
    n, ahorro, flete = 0, 0.0, 0.0
    if a and o:
        for e in juntos:
            if e["modo"] != "Avión" or e["dst"] in SIN_COSTA or not o["puntos"][0][0] <= e["kg"] <= o["max"]:
                continue
            neto = e["fl"] * (1 - tarifa(o, e["kg"]) / tarifa(a, e["kg"])) - e["v"] * extra * tasa / 365
            if neto > 0:
                n, ahorro, flete = n + 1, ahorro + neto, flete + e["fl"]
    return dict(n=n, ahorro=ahorro, flete=flete)


def precios(filas):
    """Mismo producto y trimestre, comprado a dos proveedores o más: cuánto cuesta no elegir el más barato."""
    casos, base, ahorro = [], 0.0, 0.0
    trimestre = lambda d: (lambda f: (f.year, (f.month - 1) // 3))(date.fromordinal(CERO.toordinal() + d))
    directas = [f for f in filas if f["tipo"] != "Desde depósito" and f["v"] > 0 and f["q"] > 0]
    for (prod, tri), l in agrupar(directas, lambda f: (f["prod"], trimestre(f["fe"]))).items():
        total = sum(f["q"] for f in l)
        p = {k: (sum(f["v"] for f in x) / sum(f["q"] for f in x), sum(f["q"] for f in x)) for k, x in agrupar(l, lambda f: f["prov"]).items()}
        p = {k: x for k, x in p.items() if x[1] >= 0.1 * total}
        if len(p) < 2:
            continue
        mejor = min(x[0] for x in p.values())
        a = sum((x[0] - mejor) * x[1] for x in p.values())
        base += sum(x[0] * x[1] for x in p.values())
        ahorro += a
        casos.append(dict(prod=prod, tri=tri, ahorro=a, precios=p))
    return dict(base=base, ahorro=ahorro, casos=sorted(casos, key=lambda c: -c["ahorro"]))


def stock(filas, servicio=0.95, tasa=0.2, orden=500.0, dem=1.0, plazo=1.0, variab=1.0, meses=24):
    fin = max(f["fe"] for f in filas) + 1
    ini = max(min(f["fe"] for f in filas), fin - int(meses * 30.4375))
    tramos = max(1, int((fin - ini) / 30.4375 + 0.5))
    largo = (fin - ini) / tramos
    z = NormalDist().inv_cdf(servicio)
    todos = np.array([f["fe"] - f["fp"] for f in filas if f["fp"] is not None], float)
    out = []
    for prod, l in agrupar(filas, lambda f: f["prod"]).items():
        r = [f for f in l if f["fe"] >= ini]
        q = sum(f["q"] for f in r)
        if q <= 0 or len({f["fe"] for f in r}) < 6:
            continue
        serie = np.zeros(tramos)
        for f in r:
            serie[min(tramos - 1, int((f["fe"] - ini) / largo))] += f["q"]
        lt = np.array([f["fe"] - f["fp"] for f in l if f["fp"] is not None], float)
        if len(lt) < 10:
            lt = todos
        if len(lt) == 0:
            continue
        c = sum(f["v"] for f in r) / q
        d, sd = q / (fin - ini) * dem, serie.std() / math.sqrt(largo) * dem
        L, sl = lt.mean() * plazo, lt.std() * plazo * variab
        ss = z * math.sqrt(L * sd ** 2 + d ** 2 * sl ** 2)
        eoq = math.sqrt(2 * d * 365 * orden / (tasa * c)) if c > 0 else 0
        out.append(dict(prod=prod, d=d, sd=sd, L=L, sl=sl, c=c, ss=ss, rop=d * L + ss, eoq=eoq, capital=(ss + eoq / 2) * c, solo_dem=z * math.sqrt(L) * sd * c,
                        gasto=q * c / (fin - ini) * 365))
    return sorted(out, key=lambda x: -x["gasto"])


def tanteador(filas, pesos=(30, 25, 25, 20), minimo=20):
    directas = [f for f in filas if f["tipo"] != "Desde depósito"]
    indice = defaultdict(lambda: [0.0, 0.0])
    for c in precios(filas)["casos"]:
        mejor = min(x[0] for x in c["precios"].values())
        for k, (p, q) in c["precios"].items():
            indice[k][0] += p * q
            indice[k][1] += mejor * q
    out = []
    for prov, l in agrupar(directas, lambda f: f["prov"]).items():
        lt = np.array([f["fe"] - f["fp"] for f in l if f["fp"] is not None], float)
        if len(l) < minimo or len(lt) < minimo:
            continue
        out.append(dict(prov=prov, n=len(l), valor=sum(f["v"] for f in l), atiempo=sum(f["fe"] <= f["fc"] for f in l) / len(l), plazo=float(np.median(lt)),
                        variab=float(lt.std() / lt.mean()), precio=indice[prov][0] / indice[prov][1] if indice[prov][1] else None))
    def nota(k, menos):
        v = [x[k] for x in out if x[k] is not None]
        if not v:
            return lambda x: 50.0
        a, b = min(v), max(v)
        return lambda x: 50.0 if x is None else 100.0 if a == b else 100 * ((b - x) if menos else (x - a)) / (b - a)
    f = [nota("atiempo", False), nota("plazo", True), nota("variab", True), nota("precio", True)] if out else []
    for x in out:
        x["nota"] = sum(p * g(x[k]) for p, g, k in zip(pesos, f, ("atiempo", "plazo", "variab", "precio"))) / sum(pesos)
    return sorted(out, key=lambda x: -x["nota"])


if __name__ == "__main__":
    F = leer()
    print({k: round(v, 3) for k, v in resumen(F).items()})
    D = [f for f in F if f["tipo"] == "Compra directa"]
    print("directas", {k: round(v, 3) for k, v in resumen(D).items()})
    E = envios(F); C = tarifarios(E)
    print(len(E), "envios"); [print(k, c['n'], round(c['max']), [(round(p[0]), round(p[1], 2), p[2]) for p in c['puntos']]) for k, c in C.items()]
    print('menos de 100 kg', sum(e['kg'] < 100 for e in E), f"{sum(e['fl'] for e in E if e['kg'] < 100) / 1e6:.2f}M")
    for d in (0, 1, 3, 7, 14, 21, 30, 45, 60, 90):
        r = consolidar(E, C, d, 0.2); b = barco(r["envios"], C, 30, 0.2)
        print(d, r["n"], *(f"{r[k] / 1e6:.2f}M" for k in ("antes", "ahorro", "espera", "neto")), "barco", b["n"], f"{b['ahorro'] / 1e6:.2f}M de {b['flete'] / 1e6:.2f}M")
    p = precios(F); print("precios", f"{p['ahorro'] / 1e6:.2f}M sobre {p['base'] / 1e6:.1f}M", len(p["casos"])); [print("  ", round(c["ahorro"] / 1e6, 2), c["prod"][:50], c["tri"], {k: round(x[0], 2) for k, x in c["precios"].items()}) for c in p["casos"][:6]]
    for arg in ({}, {"variab": 0.5}, {"plazo": 0.5}, {"servicio": 0.99}):
        s = stock(F, **arg); print("stock", arg, len(s), f"capital {sum(x['capital'] for x in s) / 1e6:.1f}M gasto anual {sum(x['gasto'] for x in s) / 1e6:.0f}M solo demanda {sum(x['solo_dem'] for x in s) / 1e6:.1f}M")
    for x in stock(F)[:5]: print("  ", x["prod"][:45], {k: round(float(v), 2) for k, v in x.items() if k != "prod"})
    for x in tanteador(F): print("  ", x["prov"], x["n"], f"{x['atiempo']:.0%} {x['plazo']:.0f}d cv {x['variab']:.2f} precio {x['precio'] and round(x['precio'], 3)} nota {x['nota']:.0f}")
