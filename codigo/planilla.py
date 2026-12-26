"""Arma excel/plantilla_empresa.xlsx: instrucciones, hoja para cargar entregas y control de errores."""
from datetime import date, timedelta

import xlsxwriter

from calculo import CERO, RAIZ, leer

ANIO = 2013
COLUMNAS = [  # título, campo, ancho, obligatorio, qué poner
    ("Pedido", "pedido", 12, False, "Número de la orden de compra."),
    ("Envío", "envio", 12, False, "Número de remito o despacho."),
    ("Proveedor", "prov", 24, True, "Escribilo siempre igual. “Acme” y “Acme SA” cuentan como dos."),
    ("Producto", "prod", 48, True, "Nombre o código. También siempre igual."),
    ("Categoría", "cat", 18, False, "Familia o rubro."),
    ("Origen", "ori", 26, False, "De dónde sale. Si es un país, una provincia o una ciudad grande, aparece en el mapa."),
    ("Destino", "dst", 20, True, "A dónde llega: país, provincia, sucursal o cliente."),
    ("Transporte", "modo", 14, False, "Avión, Camión, Barco, Tren o Avión chárter."),
    ("Tipo", "tipo", 16, False, "Compra directa o Desde depósito. Vacío cuenta como compra directa."),
    ("Fecha de pedido", "fp", 13, False, "Hace falta para calcular plazos y stock."),
    ("Fecha prometida", "fc", 13, False, "La primera que dio el proveedor, sin correcciones."),
    ("Fecha de entrega", "fe", 13, True, "Cuándo llegó de verdad."),
    ("Cantidad", "q", 12, True, "Unidades entregadas."),
    ("Valor", "v", 15, True, "Importe total de la fila, no el precio por unidad."),
    ("Peso (kg)", "kg", 12, False, "Peso total de la fila. Hace falta para analizar fletes."),
    ("Flete", "fl", 13, False, "Costo del envío. Vacío si no se sabe, 0 si fue gratis."),
]


def armar(destino=RAIZ / "excel" / "plantilla_empresa.xlsx"):
    filas = sorted((f for f in leer() if (CERO + timedelta(f["fe"])).year == ANIO), key=lambda f: f["fe"])
    n = len(filas)
    libro = xlsxwriter.Workbook(str(destino))
    libro.set_properties({"title": "Planilla para la Torre de Control", "author": "Gonzalo Bonifacio"})
    base = {"font_name": "Segoe UI", "font_size": 11, "valign": "vcenter"}
    F = lambda **k: libro.add_format({**base, **k})
    texto, fecha, entero, plata = F(font_size=10), F(font_size=10, num_format="dd/mm/yyyy"), F(font_size=10, num_format="#,##0"), F(font_size=10, num_format="#,##0.00")
    oscuro, claro = F(bold=True, bg_color="#0C1524", font_color="#FFFFFF", text_wrap=True), F(bold=True, bg_color="#DCE6F2", text_wrap=True)

    guia, h, ctl = libro.add_worksheet("Cómo se usa"), libro.add_worksheet("Entregas"), libro.add_worksheet("Control")

    guia.hide_gridlines(2)
    guia.set_column("A:A", 3); guia.set_column("B:B", 20); guia.set_column("C:C", 15); guia.set_column("D:D", 92)
    guia.set_row(1, 30)
    guia.write("B2", "Torre de Control: cargá los datos de tu empresa", F(bold=True, font_size=20))
    pasos = ["En la hoja Entregas, borrá las filas de ejemplo. Son %s entregas reales de %d de un programa de salud internacional." % (f"{n:,}".replace(",", "."), ANIO),
             "Pegá tus entregas, una fila por producto entregado. No cambies los títulos.",
             "Mirá la hoja Control: marca lo que falta o está mal.",
             "Guardá el archivo y soltalo en la página, en la solapa Tu empresa."]
    for i, p in enumerate(pasos):
        guia.write(3 + i, 1, f"Paso {i + 1}", F(bold=True)); guia.write(3 + i, 2, p, F())
    guia.write("B9", "Mientras más filas, mejor. Con menos de 100 varias cuentas no van a aparecer.", F(font_color="#57647A"))
    for j, t in enumerate(("Columna", "¿Hace falta?", "Qué poner")):
        guia.write(10, 1 + j, t, oscuro)
    for i, (t, _, _, ob, que) in enumerate(COLUMNAS):
        b = {"bottom": 1, "bottom_color": "#DFE5ED"}
        guia.write(11 + i, 1, t, F(bold=True, **b)); guia.write(11 + i, 2, "Sí" if ob else "Opcional", F(**b, **({"font_color": "#B54A10", "bold": True} if ob else {"font_color": "#57647A"}))); guia.write(11 + i, 3, que, F(**b))

    formato = {"fp": fecha, "fc": fecha, "fe": fecha, "q": entero, "v": plata, "kg": plata, "fl": plata}
    for j, (t, k, w, ob, _) in enumerate(COLUMNAS):
        h.set_column(j, j, w, formato.get(k, texto))
    datos = [[CERO + timedelta(f[k]) if k in ("fp", "fc", "fe") and f[k] is not None else f[k] for _, k, *_ in COLUMNAS] for f in filas]
    for i, fila in enumerate(datos, 1):
        for j, x in enumerate(fila):
            if x is None or x == "":
                continue
            (h.write_datetime if isinstance(x, date) else h.write)(i, j, x, formato.get(COLUMNAS[j][1], texto))
    h.add_table(0, 0, n, len(COLUMNAS) - 1, {"name": "Entregas", "style": "Table Style Light 9", "banded_rows": False, "columns": [{"header": c[0]} for c in COLUMNAS]})
    for j, c in enumerate(COLUMNAS):
        h.write(0, j, c[0], F(bold=True, text_wrap=True, align="right" if j >= 9 else "left", **({"bg_color": "#0C1524", "font_color": "#FFFFFF"} if c[3] else {"bg_color": "#DCE6F2"})))
    h.set_row(0, 32); h.freeze_panes(1, 4)
    ult = 20000
    h.data_validation(1, 7, ult, 7, {"validate": "list", "source": ["Avión", "Camión", "Barco", "Tren", "Avión chárter"], "error_type": "information", "error_title": "Transporte", "error_message": "Podés usar otro, pero estos son los que reconoce el tablero."})
    h.data_validation(1, 8, ult, 8, {"validate": "list", "source": ["Compra directa", "Desde depósito"]})
    for j in (9, 10, 11):
        h.data_validation(1, j, ult, j, {"validate": "date", "criteria": "between", "minimum": date(1990, 1, 1), "maximum": date(2100, 1, 1), "error_title": "Fecha", "error_message": "Escribila como 25/03/2026."})
    h.data_validation(1, 12, ult, 13, {"validate": "decimal", "criteria": ">=", "value": 0, "error_title": "Número", "error_message": "Tiene que ser un número, sin letras ni signos."})
    rojo = libro.add_format({"bg_color": "#FBD5D5"})
    for j, c in enumerate(COLUMNAS):
        if c[3]:
            L = xlsxwriter.utility.xl_col_to_name(j)
            h.conditional_format(1, j, ult, j, {"type": "formula", "criteria": f'=AND(COUNTA($A2:$P2)>0,{L}2="")', "format": rojo})
    h.conditional_format(1, 9, ult, 9, {"type": "formula", "criteria": '=AND($J2<>"",$L2<>"",$J2>$L2)', "format": rojo})

    # Control: fórmulas vivas sobre la tabla. El valor guardado es el del ejemplo, por si el programa no recalcula.
    c = lambda t: f"Entregas[{t}]"
    vacias = lambda k: sum(f[k] is None or f[k] == "" for f in filas)
    pct = lambda x: x / n
    con = [f for f in filas if f["fc"] is not None]
    ctl.hide_gridlines(2)
    ctl.set_column("A:A", 3); ctl.set_column("B:B", 46); ctl.set_column("C:C", 18); ctl.set_column("D:D", 70)
    ctl.set_row(1, 30); ctl.write("B2", "Control de la carga", F(bold=True, font_size=20))
    for j, t in enumerate(("Qué se revisa", "Filas", "Qué significa")):
        ctl.write(3, 1 + j, t, oscuro)
    num, por = F(num_format="#,##0", align="right"), F(num_format="0.0%", align="right")
    control = [
        ("Filas cargadas", f"=COUNTA({c('Producto')})", n, "Con menos de 100, varias cuentas no aparecen.", num, None),
        ("Sin fecha de entrega", f"=ROWS({c('Producto')})-COUNT({c('Fecha de entrega')})", 0, "Esas filas no se usan.", num, "mal"),
        ("Con cantidad vacía o cero", f"=ROWS({c('Producto')})-COUNTIF({c('Cantidad')},\">0\")", sum(f["q"] <= 0 for f in filas), "Esas filas no se usan.", num, "mal"),
        ("Sin valor", f"=ROWS({c('Producto')})-COUNT({c('Valor')})", 0, "Esas filas no se usan.", num, "mal"),
        ("Entregadas antes de pedirse", f"=SUMPRODUCT(({c('Fecha de pedido')}<>\"\")*({c('Fecha de entrega')}<>\"\")*({c('Fecha de pedido')}>{c('Fecha de entrega')}))",
         sum(f["fp"] is not None and f["fp"] > f["fe"] for f in filas), "Se ignora la fecha de pedido.", num, "mal"),
        ("Sin fecha de pedido", f"=ROWS({c('Producto')})-COUNT({c('Fecha de pedido')})", vacias("fp"), "No entran en los plazos ni en el stock.", num, "ojo"),
        ("Sin fecha prometida", f"=ROWS({c('Producto')})-COUNT({c('Fecha prometida')})", vacias("fc"), "No entran en la puntualidad.", num, "ojo"),
        ("Sin peso", f"=ROWS({c('Producto')})-COUNT({c('Peso (kg)')})", vacias("kg"), "No entran en el costo por kilo.", num, "ojo"),
        ("Sin flete", f"=ROWS({c('Producto')})-COUNT({c('Flete')})", vacias("fl"), "No entran en el análisis de fletes.", num, "ojo"),
        ("Gasto total", f"=SUM({c('Valor')})", sum(f["v"] for f in filas), "Comparalo con el de tu sistema.", num, None),
        ("Entregas tarde", f"=IFERROR(SUMPRODUCT(({c('Fecha prometida')}<>\"\")*({c('Fecha de entrega')}>{c('Fecha prometida')}))/COUNT({c('Fecha prometida')}),0)",
         sum(f["fe"] > f["fc"] for f in con) / len(con), "Tiene que dar igual en el tablero.", por, None),
    ]
    for i, (t, formula, valor, que, fm, nivel) in enumerate(control):
        ctl.write(4 + i, 1, t, F()); ctl.write_formula(4 + i, 2, formula, fm, valor); ctl.write(4 + i, 3, que, F(font_color="#57647A", indent=1))
        if nivel:
            ctl.conditional_format(4 + i, 2, 4 + i, 2, {"type": "cell", "criteria": ">", "value": 0, "format": rojo if nivel == "mal" else libro.add_format({"bg_color": "#FFF0C2"})})
            ctl.conditional_format(4 + i, 2, 4 + i, 2, {"type": "cell", "criteria": "=", "value": 0, "format": libro.add_format({"bg_color": "#D8F2DC"})})
    ctl.write(4 + len(control) + 1, 1, "Rojo: hay que corregirlo. Amarillo: se puede usar igual, pero con menos información.", F(font_color="#57647A"))
    guia.activate()
    libro.close()
    return n


if __name__ == "__main__":
    print(armar(), "filas de ejemplo")
