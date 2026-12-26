"""Controla que la página dé lo mismo que codigo/calculo.py y que la carga de archivos funcione.

Uso: python pruebas/probar.py   (necesita playwright y Edge o Chrome)
"""
import math
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "codigo"))
sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402

import calculo as P  # noqa: E402

bien = mal = 0


def ver(nombre, a, b, tol=1e-6):
    """Compara números, listas o textos."""
    global bien, mal
    def igual(x, y):
        if isinstance(x, (list, tuple)):
            return len(x) == len(y) and all(igual(i, j) for i, j in zip(x, y))
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            return math.isclose(x, y, rel_tol=tol, abs_tol=tol)
        return x == y
    if igual(a, b):
        bien += 1
    else:
        mal += 1
        if mal <= 12:
            print("MAL", nombre, "\n   ", str(a)[:200], "\n   ", str(b)[:200])


CUENTAS = """(que) => {
  const C = Calculo, F = que.anio ? Torre.REAL.filas.filter((f) => C.anioDe(f.fe) === que.anio) : Torre.REAL.filas, E = C.envios(F), T = C.tarifarios(E);
  const con = (d, t) => { const r = C.consolidar(E, T, d, t), b = C.barco(r.envios, T, 30, t); return [r.n, r.antes, r.ahorro, r.espera, r.neto, b.n, b.ahorro, b.flete]; };
  const st = (k) => C.stock(F, k).map((x) => [x.prod, x.d, x.L, x.sl, x.ss, x.rop, x.eoq, x.capital, x.solo_dem, x.gasto]).sort((a, b) => a[0] < b[0] ? -1 : 1);
  const p = C.precios(F), r = C.resumen(F);
  return { resumen: que.claves.map((k) => r[k]), envios: [E.length, C.suma(E, (e) => e.fl), C.suma(E, (e) => e.kg)],
    tar: Object.keys(T).sort().map((m) => [m, T[m].n, T[m].max, T[m].puntos]), con: que.dias.map(([d, t]) => con(d, t)),
    precios: [p.base, p.ahorro, p.casos.length, p.casos.slice(0, 5).map((c) => c.ahorro)], stock: que.stock.map(st),
    tanteador: que.pesos.map((w) => C.tanteador(F, w).map((x) => [x.prov, x.n, x.atiempo, x.plazo, x.variab, x.precio, x.nota]).sort((a, b) => a[0] < b[0] ? -1 : 1)) };
}"""
DIAS = [(0, .2), (1, .2), (7, .2), (21, .2), (24, .2), (45, .1), (90, .35)]
STOCK = [{}, {"variab": .5}, {"plazo": .5, "dem": 1.3}, {"servicio": .99, "tasa": .4, "orden": 1500}, {"servicio": .8}]
PESOS = [(30, 25, 25, 20), (100, 0, 0, 0), (0, 10, 60, 30)]


def cuentas(pagina, filas, anio):
    claves = list(P.resumen(filas))
    js = pagina.evaluate(CUENTAS, dict(anio=anio, claves=claves, dias=DIAS, stock=STOCK, pesos=PESOS))
    t = f"[{anio or 'todo'}] "
    ver(t + "resumen", list(P.resumen(filas).values()), js["resumen"])
    E = P.envios(filas); T = P.tarifarios(E)
    ver(t + "envíos", [len(E), sum(e["fl"] for e in E), sum(e["kg"] for e in E)], js["envios"])
    ver(t + "tarifario", [[m, T[m]["n"], T[m]["max"], T[m]["puntos"]] for m in sorted(T)], js["tar"])
    for (d, tasa), j in zip(DIAS, js["con"]):
        r = P.consolidar(E, T, d, tasa); b = P.barco(r["envios"], T, 30, tasa)
        ver(f"{t}juntar {d} días", [r["n"], r["antes"], r["ahorro"], r["espera"], r["neto"], b["n"], b["ahorro"], b["flete"]], j, 1e-5)
    p = P.precios(filas)
    ver(t + "precios", [p["base"], p["ahorro"], len(p["casos"]), [c["ahorro"] for c in p["casos"][:5]]], js["precios"])
    for k, j in zip(STOCK, js["stock"]):
        s = sorted(P.stock(filas, **k), key=lambda x: x["prod"])
        ver(f"{t}stock {k}", sorted(x["prod"] for x in s), sorted(x[0] for x in j))
        j = {x[0]: x[1:] for x in j}
        for x in s:
            ver(f"{t}stock {k} {x['prod']}", [float(x[c]) for c in ("d", "L", "sl", "ss", "rop", "eoq", "capital", "solo_dem", "gasto")], j[x["prod"]], 1e-5)
    for w, j in zip(PESOS, js["tanteador"]):
        j = {x[0]: x[1:] for x in j}
        s = P.tanteador(filas, w)
        ver(f"{t}proveedores {w}", sorted(x["prov"] for x in s), sorted(j))
        for x in s:
            ver(f"{t}nota {x['prov']} {w}", [x[c] for c in ("n", "atiempo", "plazo", "variab", "precio", "nota")], j[x["prov"]])


def carga(pagina, filas):
    excel = RAIZ / "excel" / "plantilla_empresa.xlsx"
    pagina.click("#ir-empresa")
    pagina.set_input_files("#archivo", str(excel))
    pagina.wait_for_selector("#informe .aviso b")
    aviso = pagina.inner_text("#informe")
    de2013 = [f for f in filas if P.date.fromordinal(P.CERO.toordinal() + f["fe"]).year == 2013]
    ver("planilla: filas usadas", True, "1.240 de 1.240" in aviso)
    js = pagina.evaluate("(k) => { const r = Calculo.resumen(Torre.estado().F); return k.map((x) => r[x]); }", list(P.resumen(de2013)))
    ver("planilla: mismo resultado que los datos originales", list(P.resumen(de2013).values()), js)
    pagina.click("#volver")
    ver("volver al caso real", 10324, pagina.evaluate("Torre.estado().F.length"))

    casos = {  # nombre: (contenido, codificación, filas usadas o texto del error)
        "excel argentino.csv": ("Proveedor;Artículo;Provincia;Fecha de recepción;Fecha de compra;Unidades;Importe;Kilos;Costo de flete;Transporte\n"
                                "Acería Ñandú;Tornillo;Córdoba;25/03/2026;01/03/2026;1.000;$ 1.234.567,89;12,5;$ 9.800,50;camión\n"
                                "Acería Ñandú;Tuerca;Santa Fe;5/4/26;;500;250000;;;\n", "windows-1252", 2),
        "sistema.csv": ('vendor,item,destino,fecha_entrega,qty,total,peso_kg\n"Acme, Inc.",X-1,Brazil,2026-03-25,10,1500.50,12.345\nAcme,X-2,Chile,2026-03-26,3,90.10,7.5\n', "utf-8", 2),
        "con errores.csv": ("proveedor;producto;destino;fecha_entrega;fecha_pedido;cantidad;valor\nA;p;CABA;31/02/2026;;1;10\nA;p;CABA;01/02/2026;;0;10\nA;p;CABA;01/02/2026;;1;\n;p;CABA;01/02/2026;;1;10\nA;p;CABA;01/02/2026;01/03/2026;1;10\n", "utf-8", 1),
        "sin columnas.csv": ("nombre;edad\nJuan;20\n", "utf-8", "No encontré los títulos"),
        "falta una.csv": ("proveedor;producto;destino;fecha_entrega;cantidad\nA;p;CABA;01/02/2026;1\n", "utf-8", "Faltan estas columnas: valor"),
        "vacio.csv": ("", "utf-8", "No encontré los títulos"),
        "trucho.xlsx": ("esto no es un excel", "utf-8", "no parece un Excel"),
        "viejo.xls": ("x", "utf-8", "formato viejo"),
        "malicioso.csv": ("proveedor;producto;destino;fecha_entrega;cantidad;valor\n<img src=x onerror=window.roto=1>;<b>p</b>;<script>window.roto=1</script>;01/02/2026;1;10\n", "utf-8", 1),
    }
    with tempfile.TemporaryDirectory() as d:
        for nombre, (contenido, cod, espera) in casos.items():
            ruta = Path(d) / nombre
            ruta.write_bytes(contenido.encode(cod))
            pagina.click("#solapas [data-v=empresa]")
            pagina.evaluate("document.getElementById('informe').innerHTML = ''")
            pagina.set_input_files("#archivo", str(ruta))
            pagina.wait_for_selector("#informe .aviso b")
            if isinstance(espera, int):
                ver(nombre, espera, pagina.evaluate("Torre.estado().E.filas.length"))
                for v in ("panorama", "entregas", "fletes", "proveedores", "stock", "simulador", "empresa"):
                    pagina.click(f"#solapas [data-v={v}]")
            else:
                ver(nombre, True, espera in pagina.inner_text("#informe"))
            if nombre.startswith("excel"):
                f = pagina.evaluate("Torre.estado().E.filas[0]")
                ver("coma decimal, puntos de miles y acentos", ["Acería Ñandú", 1000, 1234567.89, 12.5, 9800.5, "Camión", 24], [f["prov"], f["q"], f["v"], f["kg"], f["fl"], f["modo"], f["fe"] - f["fp"]])
            if nombre.startswith("sistema"):
                f = pagina.evaluate("Torre.estado().E.filas[0]")
                ver("punto decimal", ["Acme, Inc.", 1500.5, 12.345], [f["prov"], f["v"], f["kg"]])
            if nombre.startswith("con errores"):
                ver("fila del error", True, "fila 2" in pagina.inner_text("#informe"))
    ver("no ejecuta lo que venga en el archivo", None, pagina.evaluate("window.roto || null"))
    pagina.click("#solapas [data-v=empresa]"); pagina.click("#volver")


def simulador(pagina):
    pagina.click("#solapas [data-v=simulador]")
    total = lambda: pagina.evaluate("(() => { const e = Torre.estado(); return Calculo.simular(e.F, e.K, e.previo); })()")
    base = total()
    pagina.click("#casos button:nth-child(2)"); pagina.wait_for_timeout(80)
    ver("sin cambios no hay ahorro ni pérdida", [0, 0], [total()["total"], total()["stockAntes"] - total()["stockDespues"]])
    pagina.click("#casos button:nth-child(3)"); pagina.wait_for_timeout(80)
    ver("con fletes más caros conviene más juntar", True, total()["juntar"] > base["juntar"])
    pagina.click("#casos button:nth-child(6)"); pagina.wait_for_timeout(80)
    ver("con proveedores confiables baja el stock", True, total()["stockDespues"] < base["stockAntes"])
    pagina.click("#casos button:nth-child(1)"); pagina.wait_for_timeout(80)
    ver("volver a lo recomendado", base["total"], total()["total"])
    pagina.evaluate("(() => { const i = document.querySelector('#k-sim input[data-k=dias]'); i.value = 60; i.dispatchEvent(new Event('input', { bubbles: true })); })()"); pagina.wait_for_timeout(80)
    ver("mover una perilla cambia el resultado", True, abs(total()["total"] - base["total"]) > 1e5)
    pagina.click("#casos button:nth-child(1)")
    pagina.select_option("#f-dst", "Vietnam")
    ver("filtro por destino", 688, pagina.evaluate("Torre.estado().F.length"))
    pagina.select_option("#f-anio", "2006")
    ver("un filtro sin resultados no rompe nada", True, pagina.evaluate("Torre.estado().F.length") > 0)
    pagina.evaluate("document.getElementById('f-limpiar').click()")
    ver("quitar filtros", 10324, pagina.evaluate("Torre.estado().F.length"))


def parte(cual):
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)
        pagina = nav.new_page(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
        errores = []
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.goto((RAIZ / "index.html").as_uri())
        cual(pagina)
        ver("errores en la página", [], errores)
        nav.close()


if __name__ == "__main__":
    reloj = time.time()
    F = P.leer()
    de2014 = [f for f in F if P.date.fromordinal(P.CERO.toordinal() + f["fe"]).year == 2014]
    partes = [lambda g: cuentas(g, F, None), lambda g: cuentas(g, de2014, 2014), simulador, lambda g: carga(g, F)]
    with ThreadPoolExecutor(4) as grupo:
        list(grupo.map(parte, partes))
    print(f"{bien} controles bien, {mal} mal, {time.time() - reloj:.0f} segundos")
    sys.exit(mal > 0)
