"""Escribe el informe de Power BI (páginas y gráficos) en formato PBIP."""
import json
import shutil

from calculo import RAIZ
from modelo import DESTINO, PERILLAS, escribir_modelo

INFORME = DESTINO / "TorreDeControl.Report"
ESQ = "https://developer.microsoft.com/json-schemas/fabric/"
AZUL, NARANJA, VERDE, AMARILLO, GRIS = "#257DE0", "#F47230", "#00B894", "#F2A600", "#B4BFCD"
TINTA, TINTA2, NOCHE, LINEA, FONDO = "#16202E", "#57647A", "#0C1524", "#DFE5ED", "#F4F6F9"


def guardar(ruta, dato):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(dato, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------- piezas ----------
def lit(v):
    if isinstance(v, bool):
        t = "true" if v else "false"
    elif isinstance(v, int):
        t = f"{v}L"
    elif isinstance(v, float):
        t = f"{v:g}D"
    else:
        t = "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": t}}}


color = lambda c: {"solid": {"color": lit(c)}}
props = lambda selector=None, **k: [{"properties": {a: (b if isinstance(b, dict) else lit(b)) for a, b in k.items()}, **({"selector": selector} if selector else {})}]
C = lambda tabla, col: {"Column": {"Expression": {"SourceRef": {"Entity": tabla}}, "Property": col}}
M = lambda n: {"Measure": {"Expression": {"SourceRef": {"Entity": "Medidas"}}, "Property": n}}
PROM = lambda tabla, col: {"Aggregation": {"Expression": C(tabla, col), "Function": 1}}


def nombres(f):
    """Los dos nombres con los que Power BI identifica un campo dentro de un gráfico."""
    tipo, x = next(iter(f.items()))
    if tipo == "Aggregation":
        r, n = nombres(x["Expression"])
        return f"Avg({r})", f"Promedio de {n}"
    return f"{x['Expression']['SourceRef']['Entity']}.{x['Property']}", x["Property"]


def dato(f, nombre=None, activo=True):
    r, n = nombres(f)
    x = {"field": f, "queryRef": r, "nativeQueryRef": n}
    if "Column" in f and activo:
        x["active"] = True
    if nombre:
        x["displayName"] = nombre
    return x


def visual(id, tipo, caja, roles=None, objetos=None, titulo=None, orden=None, fondo="#FFFFFF", borde=True, filtros=None, bajada=None, extra=None):
    x, y, w, h = caja
    cont = {"background": props(show=bool(fondo), color=color(fondo or "#FFFFFF"), transparency=0.0), "border": props(show=borde, color=color(LINEA), radius=8.0),
            "title": props(show=False), "dropShadow": props(show=False), "visualHeader": props(show=False)}
    if titulo:
        cont["title"] = props(show=True, text=titulo if isinstance(titulo, str) else {"expr": titulo}, fontSize=12.0, bold=True, fontColor=color(TINTA if fondo != NOCHE else "#EAF1FB"), titleWrap=True)
    if bajada:
        cont["subTitle"] = props(show=True, text=bajada, fontSize=9.0, fontColor=color(TINTA2 if fondo != NOCHE else "#9FB2CD"), titleWrap=True)
    v = {"visualType": tipo, "objects": objetos or {}, "visualContainerObjects": cont, "drillFilterOtherVisuals": True}
    if roles and orden and tipo != "tableEx" and not any(orden[0] == (p[0] if isinstance(p, tuple) else p) for ps in roles.values() for p in ps):
        roles = {**roles, "Tooltips": [orden[0]]}  # Power BI solo ordena por campos que están en el gráfico
    if roles:
        v["query"] = {"queryState": {r: {"projections": [dato(*(p if isinstance(p, tuple) else (p,)), activo=tipo != "tableEx") for p in ps]} for r, ps in roles.items()}}
        if orden:
            v["query"]["sortDefinition"] = {"sort": [{"field": orden[0], "direction": orden[1]}], "isDefaultSort": False}
    v.update(extra or {})
    d = {"$schema": ESQ + "item/report/definition/visualContainer/2.0.0/schema.json", "name": id, "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": v}
    if filtros:
        d["filterConfig"] = {"filters": filtros}
    return d


def primeros(tabla, col, medida, n):
    """Filtro: los n con mayor valor de una medida."""
    c = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}
    return {"name": f"top{tabla}{n}", "field": C(tabla, col), "type": "TopN", "filter": {"Version": 2, "From": [
        {"Name": "s", "Expression": {"Subquery": {"Query": {"Version": 2, "From": [{"Name": "t", "Entity": tabla, "Type": 0}, {"Name": "m", "Entity": "Medidas", "Type": 0}],
            "Select": [{**c, "Name": "field"}], "OrderBy": [{"Direction": 2, "Expression": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": medida}}}], "Top": n}}}, "Type": 2},
        {"Name": "t", "Entity": tabla, "Type": 0}], "Where": [{"Condition": {"In": {"Expressions": [c], "Table": {"SourceRef": {"Source": "s"}}}}}]}}


def solo(tabla, col, valores):
    """Filtro: solo estos valores."""
    c = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}
    return {"name": f"solo{tabla}{len(valores)}", "field": C(tabla, col), "type": "Categorical", "filter": {"Version": 2, "From": [{"Name": "t", "Entity": tabla, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [c], "Values": [[lit(v)["expr"]] for v in valores]}}}]}}


def texto(id, caja, parrafos, fondo=None, borde=False):
    """parrafos: lista de (texto, tamaño, color, negrita) o de listas de esos tramos."""
    tramo = lambda t: {"value": t[0], "textStyle": {"fontFamily": "Segoe UI", "fontSize": f"{t[1]}pt", "color": t[2], **({"fontWeight": "bold"} if t[3] else {})}}
    p = [{"textRuns": [tramo(t) for t in (x if isinstance(x, list) else [x])]} for x in parrafos]
    return visual(id, "textbox", caja, objetos={"general": [{"properties": {"paragraphs": p}}]}, fondo=fondo, borde=borde)


def decision(id, caja, que):
    return texto(id, caja, [("Qué haría", 11, TINTA, True), (que, 10.5, TINTA, False)], fondo="#FFF6EF", borde=True)


def titular(id, medida, w=1264):
    """Título de la página: sale de una medida, así cambia con los datos."""
    v = visual(id, "shape", (8, 66, w, 46), objetos={"shape": props(tileShape="rectangle"), "fill": props(show=False), "outline": props(show=False)}, titulo=M(medida), fondo=None, borde=False)
    v["visual"]["visualContainerObjects"]["title"][0]["properties"]["fontSize"] = lit(18.0)
    return v


def tarjetas(id, caja, medidas, columnas, tamano=20.0, fondo="#FFFFFF"):
    """Números grandes con su nombre abajo."""
    claro = fondo != NOCHE
    d = {"id": "default"}
    return visual(id, "cardVisual", caja, {"Data": [(M(m), n) for m, n in medidas]}, {
        "value": props(d, fontSize=tamano, bold=True, fontColor=color(TINTA if claro else "#FFFFFF"), horizontalAlignment="left", labelDisplayUnits=1.0),
        "label": props(d, fontSize=9.0, fontColor=color(TINTA2 if claro else "#9FB2CD"), horizontalAlignment="left", position="belowValue", textWrap=True),
        "layout": props(columnCount=columnas, orientation=0.0, cellPadding=4) + props(d, paddingUniform=6), "padding": props(d, paddingUniform=6), "cardCalloutArea": props(d, paddingUniform=2, show=False),
        "spacing": props(d, verticalSpacing=0), "outline": props(show=False), "fillCustom": props(show=True) + props(d, fillColor=color(fondo), transparency=0.0), "divider": props(show=False), "accentBar": props(d, show=False)}, fondo=fondo)


def perilla(id, nombre, caja):
    ini = next(p[4] for p in PERILLAS if p[0] == nombre)
    f = {"filter": {"Version": 2, "From": [{"Name": "p", "Entity": nombre, "Type": 0}], "Where": [{"Condition": {"Comparison": {"ComparisonKind": 0,
         "Left": {"Column": {"Expression": {"SourceRef": {"Source": "p"}}, "Property": nombre}}, "Right": {"Literal": {"Value": f"{ini}L"}}}}}]}}
    return visual(id, "slicer", caja, {"Values": [C(nombre, nombre)]}, {"data": props(mode="Single", numericStart=float(ini)), "general": [{"properties": {"filter": f}}],
        "header": props(show=True, text=nombre, textSize=9.0, bold=True, fontColor=color(TINTA)), "slider": props(show=True, color=color(AZUL)), "numericInputStyle": props(textSize=9.0, fontColor=color(TINTA), background=color("#FFFFFF"))},
        fondo="#FFFFFF", extra={"syncGroup": {"groupName": nombre, "fieldChanges": True, "filterChanges": True}})


def filtro(id, tabla, col, caja):
    return visual(id, "slicer", caja, {"Values": [C(tabla, col)]}, {"data": props(mode="Dropdown"), "header": props(show=True, text=col, textSize=9.0, bold=True, fontColor=color(TINTA2)),
        "items": props(textSize=10.0, fontColor=color(TINTA)), "selection": props(selectAllCheckboxEnabled=True, singleSelect=False)}, extra={"syncGroup": {"groupName": "f" + col, "fieldChanges": True, "filterChanges": True}})


EJE = dict(fontSize=9.0, labelColor=color(TINTA2))
ejes = lambda x=None, y=None: {"categoryAxis": props(**{"show": True, "showAxisTitle": False, **EJE, **(x or {})}), "valueAxis": props(**{"show": True, "showAxisTitle": False, "gridlineColor": color("#E4E9F0"), "gridlineStyle": "solid", "labelDisplayUnits": 1.0, **EJE, **(y or {})})}
leyenda = {"legend": props(show=True, position="Top", showTitle=False, fontSize=9.0, labelColor=color(TINTA2))}
rotulos = {"labels": props(show=True, labelDisplayUnits=1.0, fontSize=9.0, color=color(TINTA))}
pinta = lambda tabla, col, mapa: [{"properties": {"fill": color(c)}, "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": C(tabla, col), "Right": lit(v)["expr"]}}}]}} for v, c in mapa.items()]
pinta_medida = lambda mapa: [{"properties": {"fill": color(c)}, "selector": {"metadata": f"Medidas.{m}"}} for m, c in mapa.items()]
MODOS = {"Avión": AZUL, "Camión": NARANJA, "Barco": VERDE, "Avión chárter": AMARILLO, "Sin dato": GRIS}
TIPOS = {"Compra directa": AZUL, "Desde depósito": NARANJA}


def tabla(id, caja, columnas, anchos, titulo, bajada=None, orden=None, barras=None, filtros=None):
    o = {"grid": props(gridHorizontal=True, gridHorizontalColor=color(LINEA), rowPadding=3.0, outlineColor=color(LINEA)), "columnHeaders": props(fontSize=9.5, bold=True, fontColor=color(TINTA2), backColor=color("#FFFFFF"), wordWrap=True),
         "values": props(fontSize=10.0, fontColorPrimary=color(TINTA), backColorPrimary=color("#FFFFFF"), fontColorSecondary=color(TINTA), backColorSecondary=color("#FFFFFF"), wordWrap=False), "total": props(totals=False)}
    o["columnHeaders"][0]["properties"]["autoSizeColumnWidth"] = lit(False)
    o["columnWidth"] = [{"properties": {"value": lit(float(a))}, "selector": {"metadata": nombres(x[0] if isinstance(x, tuple) else x)[0]}} for x, a in zip(columnas, anchos)]
    if barras:
        o["columnFormatting"] = [{"properties": {"dataBars": {"positiveColor": color("#9CC7F6"), "negativeColor": color("#F3B9A0"), "axisColor": color("#FFFFFF"), "reverseDirection": lit(False), "hideText": lit(False)}}, "selector": {"metadata": f"Medidas.{b}"}} for b in barras]
    return visual(id, "tableEx", caja, {"Values": columnas}, o, titulo, orden, bajada=bajada, filtros=filtros)


# ---------- páginas ----------
def paginas():
    P = []

    def pagina(nombre, titulo, *v):
        cab = [visual("banda", "shape", (0, 0, 1280, 56), objetos={"shape": props(tileShape="rectangle"), "fill": props({"id": "default"}, show=True, fillColor=color(NOCHE), transparency=0.0), "outline": props(show=False)}, fondo=None, borde=False),
               texto("marca", (12, 10, 240, 40), [("Torre de Control", 16, "#FFFFFF", True)]),
               visual("menu", "pageNavigator", (262, 11, 1006, 34), objetos={
                   "shape": props(tileShape="rectangleRounded", rectangleRoundedCurve=6), "outline": props({"id": "default"}, show=False),
                   "fill": props({"id": "default"}, show=True, fillColor=color(NOCHE), transparency=0.0) + props({"id": "hover"}, show=True, fillColor=color("#22365A"), transparency=0.0) + props({"id": "selected"}, show=True, fillColor=color(NARANJA), transparency=0.0),
                   "text": props({"id": "default"}, fontColor=color("#C6D3E6"), fontSize=10.0) + props({"id": "hover"}, fontColor=color("#FFFFFF")) + props({"id": "selected"}, fontColor=color("#1A0D04"), bold=True)}, fondo=None, borde=False)]
        P.append({"name": nombre, "titulo": titulo, "visuales": cab + list(v)})

    pagina("panorama", "Panorama",
        tarjetas("cifras", (8, 62, 1264, 90), [("Gasto", "Gasto (USD)"), ("Cantidad de entregas", "Entregas"), ("Cantidad de destinos", "Países"), ("Llegó tarde", "Llegó tarde"), ("Plazo típico", "Tarda un pedido típico"), ("Gasto en flete", "Flete (USD)"), ("Flete por kilo", "Flete por kilo (USD)")], 7),
        filtro("f1", "Calendario", "Año", (8, 156, 200, 62)), filtro("f2", "Destinos", "Destino", (216, 156, 200, 62)), filtro("f3", "Proveedores", "Proveedor", (424, 156, 200, 62)), filtro("f4", "Transportes", "Transporte", (632, 156, 200, 62)),
        visual("mapa", "scatterChart", (8, 226, 824, 486), {"Category": [C("Destinos", "Destino")], "X": [(PROM("Destinos", "Longitud"), "Longitud")], "Y": [(PROM("Destinos", "Latitud"), "Latitud")], "Size": [M("Gasto")]}, {
            "categoryAxis": props(show=False, start=-180.0, end=180.0, showAxisTitle=False, gridlineShow=False), "valueAxis": props(show=False, start=-60.0, end=85.0, showAxisTitle=False, gridlineShow=False),
            "plotArea": [{"properties": {"transparency": lit(0.0), "image": {"image": {"name": lit("mundo.png"), "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": "mundo.png"}}}, "scaling": lit("Fill")}}}}],
            "dataPoint": props(fill=color("#5AA6F5"), defaultColor=color("#5AA6F5")), "bubbles": props(bubbleSize=-22, markerShape="circle"), "markers": props(transparency=25.0, borderShow=True, borderColor=color(NOCHE), borderSize=1.0, borderTransparency=0.0), "categoryLabels": props(show=False), "fillPoint": props(show=True)}, "Dónde se gasta", fondo=NOCHE, bajada="Tocá un país para filtrar todo"),
        visual("anios", "clusteredColumnChart", (840, 156, 432, 274), {"Category": [C("Calendario", "Año")], "Y": [M("Gasto")]}, {**ejes({"axisType": "Categorical"}), "dataPoint": props(defaultColor=color(AZUL))}, "Gasto por año", (C("Calendario", "Año"), "Ascending"), bajada="En millones de USD"),
        visual("paises", "clusteredBarChart", (840, 438, 432, 274), {"Category": [C("Destinos", "Destino")], "Y": [M("Gasto")]}, {**ejes(y={"show": False, "gridlineShow": False}), **rotulos, "dataPoint": props(defaultColor=color(AZUL))}, "Países con más gasto", (M("Gasto"), "Descending"), filtros=[primeros("Destinos", "Destino", "Gasto", 8)], bajada="En millones de USD"))

    pagina("entregas", "Entregas", titular("t", "Título entregas"),
        visual("desvio", "clusteredColumnChart", (8, 122, 628, 300), {"Category": [C("Entregas", "Cuándo llegó")], "Series": [C("Entregas", "Tipo")], "Y": [M("Parte de las entregas")]}, {**ejes(), **leyenda, "dataPoint": pinta("Entregas", "Tipo", TIPOS)}, "Días entre lo prometido y lo entregado", (C("Entregas", "Cuándo llegó"), "Ascending"),
               bajada="Porcentaje de las entregas de cada tipo", filtros=[solo("Entregas", "Cuándo llegó", ["30 o más antes", "8 a 29 antes", "1 a 7 antes", "Justo ese día", "1 a 7 tarde", "8 a 30 tarde", "Más de 30 tarde"])]),
        visual("plazo", "clusteredColumnChart", (644, 122, 628, 300), {"Category": [C("Entregas", "Días de plazo")], "Y": [M("Cantidad de entregas")]}, {**ejes(), "dataPoint": props(defaultColor=color(AZUL))}, "Días entre el pedido y la entrega", (C("Entregas", "Días de plazo"), "Ascending"),
               bajada="Compras directas con fecha de pedido", filtros=[solo("Entregas", "Días de plazo", [f"{a} a {a + 29}" for a in range(0, 300, 30)] + ["300 o más"])]),
        visual("exacto", "lineChart", (8, 430, 800, 282), {"Category": [C("Calendario", "Año")], "Series": [C("Entregas", "Tipo")], "Y": [M("Justo ese día")]}, {**ejes({"axisType": "Categorical"}, {"start": 0.0, "end": 1.0}), **leyenda, "dataPoint": pinta("Entregas", "Tipo", TIPOS), "lineStyles": props(strokeWidth=2.0, showMarker=True, markerSize=6.0)}, "Entregas que figuran justo en el día prometido", (C("Calendario", "Año"), "Ascending")),
        filtro("f2", "Destinos", "Destino", (816, 430, 224, 62)), filtro("f3", "Proveedores", "Proveedor", (1048, 430, 224, 62)),
        decision("que", (816, 500, 456, 212), "Guardaría la primera fecha prometida y mediría contra esa. Con plazos que van de una semana a siete meses es raro acertar el día exacto tantas veces: mi hipótesis es que la fecha se corrige sobre la marcha. Mientras tanto, seguiría el plazo real de cada proveedor, que es lo que obliga a tener más o menos stock."))

    pagina("fletes", "Fletes", titular("t", "Título fletes"),
        visual("tarifa", "lineChart", (8, 122, 628, 300), {"Category": [C("Tarifario", "Peso")], "Series": [C("Tarifario", "Transporte")], "Y": [M("Costo del kilo")]}, {**ejes({"axisType": "Scalar", "logAxisScale": True, "axisScale": "log", "start": 20.0, "showAxisTitle": True, "titleText": "Peso del envío (kg)", "titleFontSize": 9.0}, {"logAxisScale": True, "axisScale": "log", "start": 0.8}), **leyenda, "dataPoint": pinta("Tarifario", "Transporte", MODOS),
               "lineStyles": props(strokeWidth=2.0, showMarker=True, markerSize=6.0)}, "Cuánto cuesta el kilo según el peso del envío", (C("Tarifario", "Peso"), "Ascending"), bajada="USD por kilo, mediana de cada tramo. Escalas logarítmicas", filtros=[solo("Tarifario", "Transporte", ["Avión", "Camión", "Barco"])]),
        visual("curva", "lineChart", (644, 122, 628, 300), {"Category": [C("Espera", "Días")], "Y": [(M("Ahorro neto por esperar"), "Ahorro neto"), (M("Espera elegida"), "Tu elección")]}, {**ejes({"axisType": "Scalar", "showAxisTitle": True, "titleText": "Días de espera", "titleFontSize": 9.0}), **leyenda, "dataPoint": pinta_medida({"Ahorro neto por esperar": AZUL, "Espera elegida": NARANJA}), "lineStyles": props(strokeWidth=2.5, showMarker=False) + props({"metadata": "Medidas.Espera elegida"}, showMarker=True, markerSize=11.0, markerShape="circle")}, "Qué pasa si se espera para juntar envíos", (C("Espera", "Días"), "Ascending"),
               bajada="Ahorro neto en flete, ya descontado el costo de tener la mercadería parada"),
        visual("modos", "columnChart", (8, 430, 800, 282), {"Category": [C("Calendario", "Año")], "Series": [C("Transportes", "Transporte")], "Y": [M("Gasto en flete")]}, {**ejes({"axisType": "Categorical"}), **leyenda, "dataPoint": pinta("Transportes", "Transporte", MODOS)}, "Gasto en flete por transporte", (C("Calendario", "Año"), "Ascending"), bajada="En millones de USD"),
        filtro("f2", "Destinos", "Destino", (816, 430, 224, 62)), filtro("f3", "Proveedores", "Proveedor", (1048, 430, 224, 62)),
        tarjetas("mejor", (816, 500, 456, 90), [("Mejor espera", "Espera que más ahorra"), ("Ahorro neto por esperar", "Ahorro con la espera elegida (USD)")], 2),
        decision("que", (816, 598, 456, 114), "Juntaría lo que un proveedor manda al mismo destino dentro de unas tres semanas. Los pedidos urgentes salen igual."))

    pagina("proveedores", "Proveedores", titular("t", "Título proveedores"),
        *[perilla(f"k{i}", n, (8, 122 + 98 * i, 236, 94)) for i, n in enumerate(("Peso: entregar en fecha", "Peso: tardar poco", "Peso: tardar siempre lo mismo", "Peso: buen precio"))],
        decision("que", (8, 514, 236, 198), "Llevaría esta nota a cada negociación. A los de abajo les pediría primero que tarden siempre lo mismo: un plazo largo se planifica, uno que cambia obliga a tener más stock."),
        tabla("notas", (252, 122, 1020, 368), [(C("Proveedores", "Proveedor"), "Proveedor"), M("Nota"), M("En fecha"), (M("Plazo del proveedor"), "Plazo"), M("Variación del plazo"), M("Precio contra el mejor"), (M("Entregas directas"), "Entregas"), M("Gasto")], [200, 130, 95, 95, 130, 140, 95, 95], "Nota de cada proveedor", "De 0 a 100. Entran los que tienen al menos 20 entregas con fecha. Mové las perillas y cambia el orden", (M("Nota"), "Descending"), ["Nota"],
              [{"name": "conNota", "field": M("Nota"), "type": "Advanced", "filter": {"Version": 2, "From": [{"Name": "m", "Entity": "Medidas", "Type": 0}], "Where": [{"Condition": {"Not": {"Expression": {"Comparison": {"ComparisonKind": 0, "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "Nota"}}, "Right": {"Literal": {"Value": "null"}}}}}}}]}}]),
        tabla("precios", (252, 498, 1020, 214), [(C("Productos", "Producto"), "Producto"), (M("Ahorro posible en precio"), "Se pagó de más (USD)"), M("Precio contra el mejor"), M("Gasto")], [500, 210, 160, 110], "Productos donde más se pagó de más", "Contra el proveedor más barato del mismo trimestre", (M("Ahorro posible en precio"), "Descending"), ["Ahorro posible en precio"], [primeros("Productos", "Producto", "Ahorro posible en precio", 10)]))

    pagina("stock", "Stock", titular("t", "Título stock"),
        *[perilla(f"k{i}", n, (8, 122 + 98 * i, 236, 94)) for i, n in enumerate(("Cumplir con stock", "Variación de los plazos", "Plazo de entrega", "Demanda"))],
        tarjetas("plata", (8, 514, 236, 198), [("Plata parada", "Plata parada (USD)"), ("Parte por los plazos", "Del stock de seguridad se debe a que varían los plazos")], 1),
        visual("seguridad", "barChart", (252, 122, 1020, 318), {"Category": [C("Productos", "Producto")], "Y": [(M("Seguridad por la demanda"), "Porque varía la demanda"), (M("Seguridad por los plazos"), "Porque varían los plazos")]}, {**ejes({"maxMarginFactor": 45, "preferredCategoryWidth": 11.0, "innerPadding": 25.0}), **leyenda, "dataPoint": pinta_medida({"Seguridad por la demanda": AZUL, "Seguridad por los plazos": NARANJA})}, "Stock de seguridad de los 10 productos con más gasto",
               (M("Gasto anual del producto"), "Descending"), bajada="Plata parada, en millones de USD", filtros=[primeros("Productos", "Producto", "Gasto anual del producto", 10)]),
        tabla("cuanto", (252, 448, 1020, 264), [(C("Productos", "Producto"), "Producto"), M("Clase"), M("Demanda por mes"), (M("Plazo medio del producto"), "Plazo"), M("Stock de seguridad"), M("Pedir al llegar a"), M("Lote"), M("Plata parada"), (M("Gasto anual del producto"), "Gasto anual")], [330, 55, 95, 75, 90, 90, 80, 95, 75], "Cuánto tener y cuándo pedir", "Como si todo saliera de un depósito central. El lote es la cantidad económica de pedido", (M("Gasto anual del producto"), "Descending"), ["Plata parada"]))

    cual = ["Días de espera", "Pasar de avión a barco", "Comprar al más barato", "Cumplir con stock", "Tarifas de flete", "Demanda", "Plazo de entrega", "Variación de los plazos", "Cuánto se logra", "Costo de la plata parada", "Días extra en barco", "Costo de un pedido"]
    pagina("simulador", "Simulador", titular("t", "Título simulador"),
        *[perilla(f"k{i}", n, (8 + 216 * (i % 2), 122 + 98 * (i // 2), 210, 92)) for i, n in enumerate(cual)],
        tarjetas("total", (444, 118, 828, 98), [("Ahorro total", "Ahorro total (USD)"), ("Ahorro por año", "Por año (USD)"), ("Envíos menos", "Menos envíos"), ("Plata parada hoy", "Stock necesario hoy (USD)"), ("Plata parada", "Con tus cambios (USD)")], 5, 22.0),
        visual("palancas", "clusteredBarChart", (444, 222, 410, 226), {"Category": [C("Palancas", "Palanca")], "Y": [M("Ahorro de cada palanca")]}, {**ejes(y={"show": False, "gridlineShow": False}), **rotulos, "dataPoint": props(defaultColor=color(AZUL))}, "De dónde sale el ahorro", (C("Palancas", "Palanca"), "Ascending"), bajada="En millones de USD, neto"),
        visual("stock", "clusteredBarChart", (862, 222, 410, 226), {"Y": [(M("Plata parada hoy"), "Hoy"), (M("Plata parada"), "Con tus cambios")]}, {**ejes(y={"show": False, "gridlineShow": False}), **leyenda, **rotulos, "dataPoint": pinta_medida({"Plata parada hoy": GRIS, "Plata parada": AZUL})}, "Plata parada en stock", bajada="En millones de USD"),
        visual("curva", "lineChart", (444, 456, 828, 256), {"Category": [C("Espera", "Días")], "Y": [(M("Ahorro neto por esperar"), "Ahorro neto"), (M("Espera elegida"), "Tu elección")]}, {**ejes({"axisType": "Scalar", "showAxisTitle": True, "titleText": "Días de espera", "titleFontSize": 9.0}), **leyenda, "dataPoint": pinta_medida({"Ahorro neto por esperar": AZUL, "Espera elegida": NARANJA}), "lineStyles": props(strokeWidth=2.5, showMarker=False) + props({"metadata": "Medidas.Espera elegida"}, showMarker=True, markerSize=11.0, markerShape="circle")}, "Cuántos días conviene esperar", (C("Espera", "Días"), "Ascending"), bajada="Ahorro neto en flete si se juntan envíos."))

    N = lambda t: (t, 12, TINTA, False)
    T = lambda t: (t, 15, TINTA, True)
    pagina("metodo", "Cómo se hizo",
        texto("datos", (8, 64, 628, 648), [T("De dónde salen los datos"), N("Son 10.324 entregas reales de SCMS, un programa de Estados Unidos que abasteció de medicamentos y tests de VIH a decenas de países entre 2006 y 2015. Las publicó USAID."), N(" "),
            T("Qué hubo que limpiar"), N("• 2.445 filas no tenían el flete, sino “ver envío tal”: se buscó el importe y se repartió según el valor."), N("• 1.442 tienen el flete adentro del precio y 344 lo facturan aparte: no entran en los fletes."), N("• 5.737 no tienen fecha de pedido: no entran en los plazos."), N("• 73 nombres de proveedores resultaron ser 62: se unificaron."), N(" "),
            T("Para usarlo con otra empresa"), N("Completás la planilla de Excel. En Transformar datos, editás el parámetro Archivo con la ruta de esa planilla y tocás Actualizar.")], fondo="#FFFFFF", borde=True),
        texto("cuentas", (644, 64, 628, 648), [T("Cómo se calcula"), N("• Envío: todo lo que un proveedor manda a un destino, por el mismo transporte, el mismo día."), N("• Juntar envíos: se suman los pesos y se paga la tarifa del nuevo peso. Se resta lo que cuesta tener la mercadería esperando."),
            N("• Mejor precio: mismo producto y trimestre, entre proveedores con 10 % o más de lo comprado."), N("• Stock de seguridad: z × √(plazo × σ² de la demanda + demanda² × σ² del plazo)."), N("• Lote: cantidad económica de pedido. En los productos de mucho volumen da chico: ahí manda el mínimo del proveedor o llenar el contenedor."), N(" "),
            T("Qué hay que saber antes de usarlo"), N("• Los datos no traen el stock real. El del tablero es el que haría falta según la demanda y los plazos."), N("• El plazo va del pedido a la entrega, así que incluye esperas que el cliente pudo haber pedido."),
            N("• El costo de la plata parada, el de hacer un pedido, los días extra del barco y cuánto se logra en la práctica son supuestos. Se cambian con las perillas."), N("• El ahorro es una estimación sobre lo que ya pasó, no una promesa.")], fondo="#FFFFFF", borde=True))
    return P


TEMA = {"name": "Torre de Control", "dataColors": [AZUL, NARANJA, VERDE, AMARILLO, GRIS, "#1757AC", "#7B8CA3", "#0C1524"], "foreground": TINTA, "foregroundNeutralSecondary": TINTA2, "background": "#FFFFFF", "backgroundLight": FONDO, "tableAccent": AZUL,
        "good": "#0AAC23", "neutral": AMARILLO, "bad": "#DC3C3D", "maximum": "#1757AC", "center": "#9CC7F6", "minimum": "#E3F0FD",
        "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 9, "color": TINTA2}, "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": TINTA}, "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 20, "color": TINTA}}}


def escribir_informe():
    pags = paginas()
    if INFORME.exists():
        shutil.rmtree(INFORME)
    d, r = INFORME / "definition", INFORME / "StaticResources" / "RegisteredResources"
    guardar(DESTINO / "TorreDeControl.pbip", {"$schema": ESQ + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": "TorreDeControl.Report"}}], "settings": {"enableAutoRecovery": True}})
    guardar(INFORME / "definition.pbir", {"$schema": ESQ + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": "../TorreDeControl.SemanticModel"}}})
    guardar(r / "Torre.json", TEMA)
    shutil.copy(RAIZ / "imagenes" / "mapa.png", r / "mundo.png")
    ver = {"visual": "2.5.0", "report": "3.1.0", "page": "2.3.0"}
    guardar(d / "version.json", {"$schema": ESQ + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    guardar(d / "report.json", {"$schema": ESQ + "item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY26SU12", "reportVersionAtImport": ver, "type": "SharedResources"}, "customTheme": {"name": "Torre.json", "reportVersionAtImport": ver, "type": "RegisteredResources"}},
        "objects": {"outspacePane": props(expanded=False, visible=False)},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY26SU12", "path": "BaseThemes/CY26SU12.json", "type": "BaseTheme"}]},
                             {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "Torre.json", "path": "Torre.json", "type": "CustomTheme"}, {"name": "mundo.png", "path": "mundo.png", "type": "Image"}]}]})
    guardar(d / "pages" / "pages.json", {"$schema": ESQ + "item/report/definition/pagesMetadata/1.0.0/schema.json", "pageOrder": [p["name"] for p in pags], "activePageName": pags[0]["name"]})
    for p in pags:
        guardar(d / "pages" / p["name"] / "page.json", {"$schema": ESQ + "item/report/definition/page/2.0.0/schema.json", "name": p["name"], "displayName": p["titulo"], "displayOption": "FitToPage", "height": 720, "width": 1280,
                "objects": {"background": props(color=color(FONDO), transparency=0.0), "outspace": props(color=color("#E6EBF2"), transparency=0.0)}})
        for i, v in enumerate(p["visuales"]):
            v["name"] = f"{p['name']}_{v['name']}"
            v["position"]["z"] = v["position"]["tabOrder"] = i * 1000
            guardar(d / "pages" / p["name"] / "visuals" / v["name"] / "visual.json", v)
    return len(pags), sum(len(p["visuales"]) for p in pags)


if __name__ == "__main__":
    print(escribir_modelo(), "tablas")
    print("%d páginas, %d visuales" % escribir_informe())
