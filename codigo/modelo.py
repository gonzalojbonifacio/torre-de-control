"""Escribe el modelo de Power BI (formato PBIP): tablas, relaciones, perillas y medidas."""
import json
import re
import textwrap

from calculo import RAIZ, SIN_COSTA

DESTINO = RAIZ / "powerbi"
MODELO = DESTINO / "TorreDeControl.SemanticModel"
q = lambda n: n if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) else "'" + n.replace("'", "''") + "'"


def sangrar(texto, tabs):
    return textwrap.indent(textwrap.dedent(texto).strip("\n"), "\t" * tabs)


# ---------- Power Query ----------
CAMPOS = [("pedido", "Pedido", "text"), ("envio", "Envío", "text"), ("proveedor", "Proveedor", "text"), ("producto", "Producto", "text"), ("categoria", "Categoría", "text"),
          ("origen", "Origen", "text"), ("destino", "Destino", "text"), ("modo", "Transporte", "text"), ("tipo", "Tipo", "text"), ("fecha_pedido", "Fecha de pedido", "date"),
          ("fecha_prometida", "Fecha prometida", "date"), ("fecha_entrega", "Fecha de entrega", "date"), ("cantidad", "Cantidad", "number"), ("valor", "Valor", "number"),
          ("peso_kg", "Peso (kg)", "number"), ("flete", "Flete", "number")]

M_ENTREGAS = """
let
    // Lee el CSV del caso real o la planilla de Excel de cualquier empresa
    Ruta = if Text.Contains(Archivo, ":") then Archivo else Carpeta & "\\" & Archivo,
    Crudo = if Text.EndsWith(Text.Lower(Ruta), ".xlsx")
        then Excel.Workbook(File.Contents(Ruta), null, true){[Item = "Entregas", Kind = "Table"]}[Data]
        else Table.PromoteHeaders(Csv.Document(File.Contents(Ruta), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]), [PromoteAllScalars = true]),
    Titulos = Table.RenameColumns(Crudo, {%s}, MissingField.Ignore),
    Vacios = Table.ReplaceValue(Titulos, "", null, Replacer.ReplaceValue, Table.ColumnNames(Titulos)),
    Tipos = Table.TransformColumnTypes(Vacios, {%s}, "en-US"),
    Validas = Table.SelectRows(Tipos, each [Fecha de entrega] <> null and [Cantidad] <> null and [Cantidad] > 0 and [Valor] <> null),
    Tipo = Table.ReplaceValue(Validas, null, "Compra directa", Replacer.ReplaceValue, {"Tipo"}),
    Modo = Table.ReplaceValue(Tipo, null, "Sin dato", Replacer.ReplaceValue, {"Transporte"}),
    // Días entre fechas. Si figura entregado antes de pedirse, no se usa
    Plazo = Table.AddColumn(Modo, "Plazo", each if [Fecha de pedido] = null or [Fecha de pedido] > [Fecha de entrega] then null else Duration.Days([Fecha de entrega] - [Fecha de pedido]), Int64.Type),
    Desvio = Table.AddColumn(Plazo, "Desvío", each if [Fecha prometida] = null then null else Duration.Days([Fecha de entrega] - [Fecha prometida]), Int64.Type),
    OrdenLlegada = Table.AddColumn(Desvio, "Orden llegada", each if [Desvío] = null then null else if [Desvío] <= -30 then 1 else if [Desvío] <= -8 then 2 else if [Desvío] < 0 then 3
        else if [Desvío] = 0 then 4 else if [Desvío] <= 7 then 5 else if [Desvío] <= 30 then 6 else 7, Int64.Type),
    Llegada = Table.AddColumn(OrdenLlegada, "Cuándo llegó", each if [Orden llegada] = null then null
        else {"30 o más antes", "8 a 29 antes", "1 a 7 antes", "Justo ese día", "1 a 7 tarde", "8 a 30 tarde", "Más de 30 tarde"}{[Orden llegada] - 1}, type text),
    OrdenPlazo = Table.AddColumn(Llegada, "Orden plazo", each if [Plazo] = null then null else List.Min({10, Number.IntegerDivide([Plazo], 30)}), Int64.Type),
    TramoPlazo = Table.AddColumn(OrdenPlazo, "Días de plazo", each if [Orden plazo] = null then null else if [Orden plazo] = 10 then "300 o más"
        else Text.From([Orden plazo] * 30) & " a " & Text.From([Orden plazo] * 30 + 29), type text),
    Trimestre = Table.AddColumn(TramoPlazo, "Trimestre", each Date.Year([Fecha de entrega]) * 10 + Date.QuarterOfYear([Fecha de entrega]), Int64.Type),
    // Últimos 24 meses partidos en tramos iguales, para medir cuánto varía la demanda
    Fin = Date.AddDays(List.Max(Trimestre[Fecha de entrega]), 1),
    Inicio = List.Max({List.Min(Trimestre[Fecha de entrega]), Date.AddDays(Fin, -730)}),
    Largo = Duration.Days(Fin - Inicio),
    Tramos = List.Max({1, Number.RoundDown(Largo / 30.4375 + 0.5)}),
    MesMovil = Table.AddColumn(Trimestre, "Mes móvil", each if [Fecha de entrega] < Inicio then null
        else 1 + List.Min({Tramos - 1, Number.RoundDown(Duration.Days([Fecha de entrega] - Inicio) / (Largo / Tramos))}), Int64.Type),
    // El precio más bajo del mismo producto en el mismo trimestre, entre proveedores con 10 %% o más de lo comprado
    Directas = Table.SelectRows(MesMovil, each [Tipo] <> "Desde depósito" and [Valor] > 0),
    PorProveedor = Table.Group(Directas, {"Producto", "Trimestre", "Proveedor"}, {{"q", each List.Sum([Cantidad]), type number}, {"v", each List.Sum([Valor]), type number}}),
    PorProducto = Table.Group(PorProveedor, {"Producto", "Trimestre"}, {{"filas", each let t = List.Sum([q]) in Table.SelectRows(_, each [q] >= 0.1 * t), type table}}),
    Comparables = Table.SelectRows(PorProducto, each Table.RowCount([filas]) >= 2),
    ConMejor = Table.AddColumn(Comparables, "Mejor precio", each List.Min(List.Transform(Table.ToRecords([filas]), each [v] / [q])), type number),
    Precios = Table.RenameColumns(Table.ExpandTableColumn(ConMejor, "filas", {"Proveedor"}), {{"Producto", "p1"}, {"Trimestre", "p2"}, {"Proveedor", "p3"}}),
    Unida = Table.Join(MesMovil, {"Producto", "Trimestre", "Proveedor"}, Table.Buffer(Precios), {"p1", "p2", "p3"}, JoinKind.LeftOuter),
    SoloDirectas = Table.AddColumn(Unida, "Mejor precio del trimestre", each if [Tipo] <> "Desde depósito" and [Valor] > 0 then [Mejor precio] else null, type number)
in
    Table.RemoveColumns(SoloDirectas, {"p1", "p2", "p3", "Mejor precio"})
""" % (", ".join('{"%s", "%s"}' % (a, b) for a, b, _ in CAMPOS), ", ".join('{"%s", type %s}' % (b, c) for _, b, c in CAMPOS))

M_ENVIOS = """
let
    // Un envío es todo lo que un proveedor manda a un destino, por el mismo transporte, el mismo día
    Con = Table.SelectRows(Entregas, each [Flete] <> null and [#"Peso (kg)"] <> null),
    Juntos = Table.Group(Con, {"Destino", "Transporte", "Proveedor", "Fecha de entrega"}, {{"Peso", each List.Sum([#"Peso (kg)"]), type number}, {"Flete", each List.Sum([Flete]), type number}, {"Valor", each List.Sum([Valor]), type number}}),
    Fecha = Table.AddColumn(Juntos, "Dia", each Number.From([Fecha de entrega]), type number)
in
    Table.Buffer(Table.SelectRows(Fecha, each [Flete] > 0 and [Peso] > 0))
"""

M_TARIFAS = """
let
    // Costo por kilo según el peso, por transporte: mediana de cada tramo con 8 envíos o más
    Cortes = {0, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 20000, 1E+99},
    Armar = (t as table) as list => let
        Pares = List.Buffer(Table.ToRows(Table.SelectColumns(t, {"Peso", "Flete"}))),
        Tope = List.Percentile(List.Transform(Pares, each _{0}), 0.99),
        Tramos = List.Transform({0..9}, (i) => List.Select(Pares, each _{0} >= Cortes{i} and _{0} < Cortes{i + 1})),
        Con = List.Transform(List.Select(Tramos, each List.Count(_) >= 8), (l) => {List.Median(List.Transform(l, each _{0})), List.Median(List.Transform(l, each _{1} / _{0})), List.Count(l)}),
        // El costo por kilo nunca sube con el peso
        Puntos = List.Accumulate(Con, {}, (a, p) => a & {{p{0}, if List.IsEmpty(a) then p{1} else List.Min({p{1}, List.Last(a){1}}), p{2}, Tope}})
    in
        if List.Count(Puntos) >= 2 then Puntos else {},
    PorModo = Table.Group(Envios, {"Transporte"}, {{"puntos", Armar, type list}}),
    Filas = List.TransformMany(Table.ToRows(PorModo), each _{1}, (m, p) => {m{0}} & p)
in
    Table.Buffer(#table(type table [Transporte = text, Peso = number, Costo por kilo = number, Envíos = Int64.Type, Tope = number], Filas))
"""

M_COSTO = """
(t as record, kg as number) as number =>
let
    // Interpola en escala logarítmica entre los dos puntos vecinos del tarifario
    i = List.Count(List.Select(t[peso], each _ < kg)),
    a = t[peso]{i - 1},
    ua = t[costo]{i - 1},
    b = t[peso]{i},
    ub = t[costo]{i}
in
    if i = 0 then t[costo]{0} else if i = List.Count(t[peso]) then ua
    else ua * Number.Exp(Number.Ln(kg / a) / Number.Ln(b / a) * Number.Ln(ub / ua))
"""

M_ESPERA = """
let
    // Junta los envíos de igual proveedor, destino y transporte que salen dentro de 0, 3, 6... 90 días
    Ventanas = List.Buffer(List.Numbers(0, 31, 3)),
    SinCosta = List.Buffer({%s}),
    Modos = List.Buffer(List.Distinct(Tarifas[Transporte])),
    Tabla = (m as text) => let f = Table.SelectRows(Tarifas, each [Transporte] = m) in [peso = List.Buffer(f[Peso]), costo = List.Buffer(f[Costo por kilo]), tope = List.First(f[Tope])],
    Dicc = Record.FromList(List.Buffer(List.Transform(Modos, Tabla)), Modos),
    Avion = Record.FieldOrDefault(Dicc, "Avión", null),
    Barco = Record.FieldOrDefault(Dicc, "Barco", null),
    ConCosto = Table.Buffer(Table.Sort(Table.AddColumn(Envios, "Costo", (e) => let t = Record.FieldOrDefault(Dicc, e[Transporte], null) in if t = null then 0 else e[Peso] * CostoPorKilo(t, e[Peso]), type number), "Dia")),
    // Cada envío queda como {día, peso, flete, valor, costo según tarifario}
    Grupos = Table.Group(ConCosto, {"Destino", "Transporte", "Proveedor"}, {{"l", each List.Buffer(Table.ToRows(Table.SelectColumns(_, {"Dia", "Peso", "Flete", "Valor", "Costo"}))), type list}}),
    Lotes = (l as list, tope as number, dias as number) as list => let
        s = List.Accumulate(l, {{}, {}, 0, 0}, (s, e) =>
            if List.IsEmpty(s{1}) then {{}, {e}, e{0}, e{1}}
            else if e{0} - s{2} > dias or s{3} + e{1} > tope then {s{0} & {s{1}}, {e}, e{0}, e{1}}
            else {s{0}, s{1} & {e}, s{2}, s{3} + e{1}})
    in
        s{0} & {s{1}},
    PorMar = (modo as text, destino as text, kg as number, flete as number) => if modo <> "Avión" or Avion = null or Barco = null or kg < Barco[peso]{0} or kg > Barco[tope] or List.Contains(SinCosta, destino)
        then null else flete * CostoPorKilo(Barco, kg) / CostoPorKilo(Avion, kg),
    Fila = (g as list, t as nullable record, dias as number, lote as list) as list => let
        solo = List.Count(lote) = 1,
        kg = if solo then lote{0}{1} else List.Sum(List.Transform(lote, each _{1})),
        antes = if solo then lote{0}{2} else List.Sum(List.Transform(lote, each _{2})),
        valor = if solo then lote{0}{3} else List.Sum(List.Transform(lote, each _{3})),
        sale = List.Last(lote){0},
        flete = if solo or t = null then antes else antes * kg * CostoPorKilo(t, kg) / List.Sum(List.Transform(lote, each _{4})),
        parado = if solo then 0 else List.Sum(List.Transform(lote, each _{3} * (sale - _{0})))
    in
        {dias, g{0}, g{1}, g{2}, Date.From(sale), kg, valor, antes, flete, parado, PorMar(g{1}, g{0}, kg, flete)},
    Todo = List.TransformMany(Table.ToRows(Grupos), (g) => let t = Record.FieldOrDefault(Dicc, g{1}, null) in
            List.TransformMany(Ventanas, (d) => if d = 0 or t = null then List.Transform(g{3}, each {_}) else Lotes(g{3}, t[tope], d), (d, lote) => Fila(g, t, d, lote)), (g, fila) => fila)
in
    #table(type table [Días = Int64.Type, Destino = text, Transporte = text, Proveedor = text, Fecha = date, Peso = number, Valor = number, Flete antes = number, Flete = number, Valor por día = number, Flete en barco = nullable number], Todo)
""" % ", ".join(f'"{x}"' for x in sorted(SIN_COSTA))

M_TARIFARIO = """
Table.RemoveColumns(Tarifas, {"Tope"})
"""

M_DESTINOS = """
let
    Clave = Table.Buffer(Table.TransformColumns(Lugares, {{"lugar", Text.Lower, type text}})),
    Lista = Table.Distinct(Table.SelectColumns(Entregas, {"Destino"})),
    Junta = Table.AddColumn(Lista, "k", each Text.Lower(Text.Trim([Destino])), type text),
    Unida = Table.Join(Junta, {"k"}, Clave, {"lugar"}, JoinKind.LeftOuter)
in
    Table.RenameColumns(Table.SelectColumns(Unida, {"Destino", "latitud", "longitud"}), {{"latitud", "Latitud"}, {"longitud", "Longitud"}})
"""

# ---------- tablas ----------
TIPO = {"text": "string", "date": "dateTime", "number": "double", "int": "int64"}


def columna(nombre, tipo, oculta=False, orden=None, formato=None, clave=False, expr=None, origen=None, extra=""):
    s = f"\tcolumn {q(nombre)}" + (f" =\n{sangrar(expr, 3)}" if expr else "") + "\n"
    s += f"\t\tdataType: {TIPO[tipo]}\n"
    if clave:
        s += "\t\tisKey\n"
    if oculta:
        s += "\t\tisHidden\n"
    if formato or tipo == "date":
        s += f"\t\tformatString: {formato or 'dd/mm/yyyy'}\n"
    s += "\t\tsummarizeBy: none\n"
    if not expr:
        s += f"\t\tsourceColumn: {origen or nombre}\n"
    if orden:
        s += f"\t\tsortByColumn: {q(orden)}\n"
    return s + extra + "\n"


def tabla(nombre, columnas, fuente, tipo="m", medidas="", extra=""):
    return f"table {q(nombre)}\n{extra}\n{medidas}" + "".join(columnas) + f"\tpartition {q(nombre)} = {tipo}\n\t\tmode: import\n\t\tsource =\n{sangrar(fuente, 4)}\n"


def medida(nombre, dax, formato=None, carpeta=None, descripcion=None, oculta=False):
    s = f"\t/// {descripcion}\n" if descripcion else ""
    s += f"\tmeasure {q(nombre)} =\n{sangrar(dax, 3)}\n"
    if formato:
        s += f"\t\tformatString: {formato}\n"
    if carpeta:
        s += f"\t\tdisplayFolder: {carpeta}\n"
    if oculta:
        s += "\t\tisHidden\n"
    return s + "\n"


# Perillas: tabla, desde, hasta, paso, valor inicial, formato
PERILLAS = [("Días de espera", 0, 90, 3, 21, "0"), ("Pasar de avión a barco", 0, 100, 5, 50, '0" %"'), ("Comprar al más barato", 0, 100, 5, 50, '0" %"'), ("Cumplir con stock", 80, 99, 1, 95, '0" %"'),
            ("Tarifas de flete", -30, 100, 5, 0, '+0" %";-0" %";0" %"'), ("Demanda", 50, 200, 5, 100, '0" %"'), ("Plazo de entrega", 40, 200, 5, 100, '0" %"'), ("Variación de los plazos", 20, 200, 5, 100, '0" %"'),
            ("Cuánto se logra", 10, 100, 5, 70, '0" %"'), ("Costo de la plata parada", 5, 80, 1, 20, '0" %"'), ("Días extra en barco", 10, 60, 1, 30, "0"), ("Costo de un pedido", 50, 5000, 50, 500, "#,0"),
            ("Peso: entregar en fecha", 0, 100, 5, 30, "0"), ("Peso: tardar poco", 0, 100, 5, 25, "0"), ("Peso: tardar siempre lo mismo", 0, 100, 5, 25, "0"), ("Peso: buen precio", 0, 100, 5, 20, "0")]
K = lambda n: f"[{n} elegido]"


def perilla(n, a, b, paso, ini, formato):
    m = medida(f"{n} elegido", f"SELECTEDVALUE({q(n) if ' ' in n else chr(39) + n + chr(39)}[{n}], {ini})", formato, oculta=True)
    c = columna(n, "int", formato=formato, origen="[Value]", extra='\n\t\textendedProperty ParameterMetadata =\n\t\t\t\t{\n\t\t\t\t  "version": 0\n\t\t\t\t}\n')
    return tabla(n, [c], f"GENERATESERIES({a}, {b}, {paso})", "calculated", m)


PCT, NUM = "0.0%", "#,0"
MILL = '#,0,,.0" M"'


def medidas():
    G, P, S, I, N = "1 Gasto y entregas", "2 Fletes", "3 Stock", "4 Simulador", "5 Proveedores"
    m = [
        medida("Gasto", "SUM(Entregas[Valor])", MILL, G, "Valor de lo entregado"),
        medida("Cantidad de entregas", "COUNTROWS(Entregas)", NUM, G),
        medida("Cantidad de destinos", "DISTINCTCOUNT(Entregas[Destino])", NUM, G),
        medida("Cantidad de productos", "DISTINCTCOUNT(Entregas[Producto])", NUM, G),
        medida("Cantidad de proveedores", 'CALCULATE(DISTINCTCOUNT(Entregas[Proveedor]), KEEPFILTERS(Entregas[Proveedor] <> "Depósito regional"))', NUM, G, "Sin contar el depósito propio"),
        medida("Llegó tarde", "DIVIDE(CALCULATE(COUNTROWS(Entregas), KEEPFILTERS(Entregas[Desvío] > 0)), COUNT(Entregas[Desvío]))", PCT, G),
        medida("Justo ese día", "DIVIDE(CALCULATE(COUNTROWS(Entregas), KEEPFILTERS(Entregas[Orden llegada] = 4)), COUNT(Entregas[Desvío]))", PCT, G),
        medida("Plazo típico", "MEDIAN(Entregas[Plazo])", '#,0" días"', G, "Mediana de días entre el pedido y la entrega"),
        medida("Parte de las entregas", "DIVIDE([Cantidad de entregas], CALCULATE([Cantidad de entregas], ALLSELECTED(Entregas[Cuándo llegó], Entregas[Orden llegada])))", "0%", G, "Sobre el total de cada tipo de entrega"),
        medida("Gasto en flete", "SUM(Entregas[Flete])", MILL, P),
        medida("Flete sobre el valor", "DIVIDE([Gasto en flete], CALCULATE(SUM(Entregas[Valor]), NOT ISBLANK(Entregas[Flete])))", PCT, P),
        medida("Flete por kilo", "CALCULATE(DIVIDE(SUM(Entregas[Flete]), SUM(Entregas[Peso (kg)])), NOT ISBLANK(Entregas[Flete]), Entregas[Peso (kg)] > 0)", "#,0.00", P),
        medida("Costo del kilo", "AVERAGE(Tarifario[Costo por kilo])", "#,0.00", P),
        medida("Envíos con esa espera", "COUNTROWS(Espera)", NUM, P, oculta=True),
        medida("Ahorro neto por esperar", f"""
            VAR dias = SELECTEDVALUE(Espera[Días], {K('Días de espera')})
            VAR hoy = CALCULATE(SUM(Espera[Flete]), Espera[Días] = 0)
            VAR juntando = CALCULATE(SUM(Espera[Flete]), Espera[Días] = dias)
            VAR parado = CALCULATE(SUM(Espera[Valor por día]), Espera[Días] = dias)
            RETURN (hoy - juntando) * (1 + {K('Tarifas de flete')} / 100) - parado * {K('Costo de la plata parada')} / 100 / 365""", MILL, P, "Lo que baja el flete menos lo que cuesta tener la mercadería esperando"),
        medida("Mejor espera", """
            VAR curva = ADDCOLUMNS(CALCULATETABLE(VALUES(Espera[Días]), ALL(Espera[Días])), "@ahorro", [Ahorro neto por esperar])
            RETURN MAXX(TOPN(1, curva, [@ahorro], DESC, Espera[Días], ASC), Espera[Días])""", '0" días"', P),
        medida("Años", "DIVIDE(CALCULATE(MAX(Entregas[Fecha de entrega]) - MIN(Entregas[Fecha de entrega]) + 1, ALL(Entregas)), 365.25)", "0.0", I, oculta=True),
        medida("Espera elegida", "IF(HASONEVALUE(Espera[Días]) && SELECTEDVALUE(Espera[Días]) = [Días de espera elegido], [Ahorro neto por esperar])", MILL, P, "Solo tiene valor en los días elegidos: marca el punto en la curva"),
        medida("Ahorro por juntar envíos", f"CALCULATE([Ahorro neto por esperar], REMOVEFILTERS(Espera[Días])) * {K('Cuánto se logra')} / 100", MILL, I),
        medida("Ahorro por usar más barco", f"""
            VAR dias = {K('Días de espera')}
            VAR alza = 1 + {K('Tarifas de flete')} / 100
            VAR porDia = {K('Días extra en barco')} * {K('Costo de la plata parada')} / 100 / 365
            VAR posible = SUMX(CALCULATETABLE(Espera, Espera[Días] = dias, NOT ISBLANK(Espera[Flete en barco])), MAX(0, (Espera[Flete] - Espera[Flete en barco]) * alza - Espera[Valor] * porDia))
            RETURN posible * {K('Pasar de avión a barco')} / 100 * {K('Cuánto se logra')} / 100""", MILL, I),
        medida("Ahorro posible en precio", "SUMX(FILTER(Entregas, NOT ISBLANK(Entregas[Mejor precio del trimestre])), Entregas[Valor] - Entregas[Mejor precio del trimestre] * Entregas[Cantidad])", MILL, N,
               "Comprar siempre al más barato, para el mismo producto y trimestre"),
        medida("Ahorro por mejor precio", f"[Ahorro posible en precio] * {K('Comprar al más barato')} / 100 * {K('Cuánto se logra')} / 100", MILL, I),
        medida("Ahorro total", "[Ahorro por juntar envíos] + [Ahorro por usar más barco] + [Ahorro por mejor precio]", MILL, I),
        medida("Ahorro por año", "DIVIDE([Ahorro total], [Años])", MILL, I),
        medida("Ahorro de cada palanca", """
            SWITCH(SELECTEDVALUE(Palancas[Palanca]), "Juntar envíos", [Ahorro por juntar envíos], "Más barco", [Ahorro por usar más barco], "Mejor precio", [Ahorro por mejor precio], [Ahorro total])""", MILL, I),
        medida("Envíos menos", f"""
            VAR dias = {K('Días de espera')}
            RETURN 1 - DIVIDE(CALCULATE(COUNTROWS(Espera), Espera[Días] = dias), CALCULATE(COUNTROWS(Espera), Espera[Días] = 0))""", "0%", I),
    ]
    z = f"VAR z = NORM.S.INV({K('Cumplir con stock')} / 100)"
    dem, pl, va = f"{K('Demanda')} / 100", f"{K('Plazo de entrega')} / 100", f"{K('Variación de los plazos')} / 100"
    seg = "z * SQRT(Productos[Plazo medio] * pl * (Productos[Desvío diario] * dem) ^ 2 + (Productos[Demanda diaria] * dem) ^ 2 * (Productos[Desvío del plazo] * pl * va) ^ 2)"
    lote = "SQRT(2 * Productos[Demanda diaria] * dem * 365 * orden / (tasa * Productos[Costo unitario]))"
    var = f"VAR dem = {dem}\nVAR pl = {pl}\nVAR va = {va}"
    var2 = f"VAR orden = {K('Costo de un pedido')}\nVAR tasa = {K('Costo de la plata parada')} / 100"
    f = lambda cuerpo, *v: "\n".join(v) + f"\nRETURN SUMX(FILTER(Productos, Productos[Se calcula]), {cuerpo})"
    m += [
        medida("Stock de seguridad", f(seg, z, var), NUM, S, "z por la raíz de: plazo por varianza de la demanda, más demanda al cuadrado por varianza del plazo"),
        medida("Pedir al llegar a", f(f"Productos[Demanda diaria] * dem * Productos[Plazo medio] * pl + {seg}", z, var), NUM, S),
        medida("Lote", f(lote, var, var2), NUM, S, "Cantidad económica de pedido (EOQ)"),
        medida("Demanda por mes", f("Productos[Demanda diaria] * dem * 30.4375", var), NUM, S),
        medida("Plazo medio del producto", "AVERAGEX(FILTER(Productos, Productos[Se calcula]), Productos[Plazo medio])", '0" días"', S),
        medida("Seguridad por la demanda", f("z * SQRT(Productos[Plazo medio] * pl) * Productos[Desvío diario] * dem * Productos[Costo unitario]", z, var), MILL, S),
        medida("Seguridad por los plazos", f(f"{seg} * Productos[Costo unitario]", z, var) + " - [Seguridad por la demanda]", MILL, S),
        medida("Plata en stock de seguridad", "[Seguridad por la demanda] + [Seguridad por los plazos]", MILL, S),
        medida("Parte por los plazos", "DIVIDE([Seguridad por los plazos], [Plata en stock de seguridad])", "0%", S),
        medida("Plata parada", f(f"({seg} + {lote} / 2) * Productos[Costo unitario]", z, var, var2), MILL, S, "Stock de seguridad más medio lote, a costo"),
        medida("Plata parada hoy", f(f"({seg} + {lote} / 2) * Productos[Costo unitario]", "VAR z = NORM.S.INV(0.95)", "VAR dem = 1\nVAR pl = 1\nVAR va = 1", var2), MILL, S, "Con 95 % de nivel de servicio y la demanda y los plazos como vienen"),
        medida("Gasto anual del producto", f("Productos[Demanda diaria] * 365 * Productos[Costo unitario]", "VAR nada = 0"), MILL, S),
        medida("Clase", """
            VAR este = [Gasto anual del producto]
            VAR todos = ADDCOLUMNS(ALL(Productos), "@g", [Gasto anual del producto])
            VAR antes = SUMX(FILTER(todos, [@g] > este), [@g])
            VAR parte = DIVIDE(antes, SUMX(todos, [@g]))
            RETURN IF(NOT ISBLANK(este) && HASONEVALUE(Productos[Producto]), IF(parte < 0.8, "A", IF(parte < 0.95, "B", "C")))""", None, S, "A: productos que suman el 80 % del gasto. B: hasta el 95 %. C: el resto"),
    ]
    D = 'KEEPFILTERS(Entregas[Tipo] <> "Desde depósito")'
    m += [
        medida("Entregas directas", f"CALCULATE(COUNTROWS(Entregas), {D})", NUM, N),
        medida("En fecha", f"CALCULATE(DIVIDE(CALCULATE(COUNTROWS(Entregas), KEEPFILTERS(Entregas[Orden llegada] <= 4), NOT ISBLANK(Entregas[Desvío])), COUNT(Entregas[Desvío])), {D})", "0%", N),
        medida("Plazo del proveedor", f"CALCULATE(MEDIAN(Entregas[Plazo]), {D})", '0" días"', N),
        medida("Variación del plazo", f"CALCULATE(DIVIDE(STDEV.P(Entregas[Plazo]), AVERAGE(Entregas[Plazo])), {D})", "0%", N, "Desvío del plazo sobre su promedio"),
        medida("Precio contra el mejor", """
            VAR c = FILTER(Entregas, NOT ISBLANK(Entregas[Mejor precio del trimestre]))
            VAR r = DIVIDE(SUMX(c, Entregas[Valor]), SUMX(c, Entregas[Mejor precio del trimestre] * Entregas[Cantidad]))
            RETURN IF(NOT ISBLANK(r), r - 1)""", "+0.0%;-0.0%;0.0%", N),
        medida("Alcanza para evaluar", f"[Entregas directas] >= 20 && CALCULATE(COUNT(Entregas[Plazo]), {D}) >= 20", None, N, oculta=True),
        medida("Nota", f"""
            VAR t = ADDCOLUMNS(FILTER(ALL(Proveedores[Proveedor]), [Alcanza para evaluar]), "@a", [En fecha], "@b", [Plazo del proveedor], "@c", [Variación del plazo], "@d", [Precio contra el mejor])
            VAR a = DIVIDE([En fecha] - MINX(t, [@a]), MAXX(t, [@a]) - MINX(t, [@a]), 1)
            VAR b = DIVIDE(MAXX(t, [@b]) - [Plazo del proveedor], MAXX(t, [@b]) - MINX(t, [@b]), 1)
            VAR c = DIVIDE(MAXX(t, [@c]) - [Variación del plazo], MAXX(t, [@c]) - MINX(t, [@c]), 1)
            VAR p = [Precio contra el mejor]
            VAR d = IF(ISBLANK(p), 0.5, DIVIDE(MAXX(t, [@d]) - p, MAXX(t, [@d]) - MINX(t, [@d]), 1))
            VAR w1 = {K('Peso: entregar en fecha')}
            VAR w2 = {K('Peso: tardar poco')}
            VAR w3 = {K('Peso: tardar siempre lo mismo')}
            VAR w4 = {K('Peso: buen precio')}
            RETURN IF(HASONEVALUE(Proveedores[Proveedor]) && [Alcanza para evaluar], 100 * DIVIDE(a * w1 + b * w2 + c * w3 + d * w4, w1 + w2 + w3 + w4))""", "0", N, "De 0 a 100, comparando a cada proveedor con el mejor y el peor en cada cosa"),
    ]
    T = "6 Títulos"
    m += [
        medida("Título entregas", 'VAR d = CALCULATE([Justo ese día], KEEPFILTERS(Entregas[Tipo] = "Compra directa")) RETURN "El " & FORMAT(d * 100, "0") & " % de las compras directas figura justo a tiempo. Es demasiado bueno"', None, T),
        medida("Título fletes", """
            VAR modo = "Avión"
            VAR t = CALCULATETABLE(Tarifario, Tarifario[Transporte] = modo)
            RETURN "El kilo cuesta " & FORMAT(DIVIDE(MAXX(t, Tarifario[Costo por kilo]), MINX(t, Tarifario[Costo por kilo])), "0") & " veces más en un envío chico que en uno grande" """, None, T),
        medida("Título proveedores", """
            VAR t = ADDCOLUMNS(FILTER(ALL(Proveedores[Proveedor]), [Alcanza para evaluar]), "@n", [Nota])
            RETURN MAXX(TOPN(1, t, [@n], DESC), Proveedores[Proveedor]) & " queda primero y " & MAXX(TOPN(1, t, [@n], ASC), Proveedores[Proveedor]) & ", último" """, None, T),
        medida("Título stock", '"El " & FORMAT([Parte por los plazos] * 100, "0") & " % del stock de seguridad existe solo porque los plazos varían"', None, T),
        medida("Título simulador", '"USD " & FORMAT([Ahorro total] / 1000000, "#,0.0") & " M de ahorro en " & FORMAT([Años], "0") & IF(ROUND([Años], 0) = 1, " año, ", " años, ") & FORMAT([Envíos menos] * 100, "0") & " % menos de envíos"', None, T),
    ]
    return "".join(m)


def escribir_modelo():
    d = MODELO / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    # Las ubicaciones salen de la misma lista que usa la página. Van adentro del modelo para no mezclar dos archivos
    js = (RAIZ / "app" / "lugares.js").read_text(encoding="utf-8")
    lug = re.findall(r'"([^"]+)": \[(-?[\d.]+), (-?[\d.]+)', js)
    lugares = "#table(type table [lugar = text, latitud = number, longitud = number], {\n" + ",\n".join(f'    {{"{a}", {b}, {c}}}' for a, b, c in dict((x[0], x) for x in lug).values()) + "\n})"

    ent = [columna(b, c, oculta=b in ("Proveedor", "Producto", "Destino", "Transporte", "Categoría"), formato={"number": "#,0.00"}.get(c)) for _, b, c in CAMPOS]
    ent += [columna("Plazo", "int"), columna("Desvío", "int"), columna("Orden llegada", "int", True), columna("Cuándo llegó", "text", orden="Orden llegada"), columna("Orden plazo", "int", True),
            columna("Días de plazo", "text", orden="Orden plazo"), columna("Trimestre", "int"), columna("Mes móvil", "int", True), columna("Mejor precio del trimestre", "number", formato="#,0.00")]
    ventana = "NOT ISBLANK(Entregas[Mes móvil])"
    prod = [
        columna("Producto", "text", clave=True), columna("Categoría", "text"),
        columna("Demanda diaria", "number", True, expr=f"DIVIDE(CALCULATE(SUM(Entregas[Cantidad]), {ventana}), MAX(Ventana[Días]))"),
        columna("Desvío diario", "number", True, expr="""
            VAR n = MAX(Ventana[Tramos])
            VAR serie = ADDCOLUMNS(GENERATESERIES(1, n), "@q", VAR m = [Value] RETURN CALCULATE(SUM(Entregas[Cantidad]), Entregas[Mes móvil] = m) + 0)
            RETURN STDEVX.P(serie, [@q]) / SQRT(MAX(Ventana[Días]) / n)"""),
        columna("Plazo medio", "number", True, expr="IF(CALCULATE(COUNT(Entregas[Plazo])) >= 10, CALCULATE(AVERAGE(Entregas[Plazo])), CALCULATE(AVERAGE(Entregas[Plazo]), ALL(Productos)))"),
        columna("Desvío del plazo", "number", True, expr="IF(CALCULATE(COUNT(Entregas[Plazo])) >= 10, CALCULATE(STDEV.P(Entregas[Plazo])), CALCULATE(STDEV.P(Entregas[Plazo]), ALL(Productos)))"),
        columna("Costo unitario", "number", True, expr=f"CALCULATE(DIVIDE(SUM(Entregas[Valor]), SUM(Entregas[Cantidad])), {ventana})"),
        columna("Se calcula", "int", True, expr=f"IF(CALCULATE(DISTINCTCOUNT(Entregas[Fecha de entrega]), {ventana}) >= 6 && Productos[Costo unitario] > 0 && NOT ISBLANK(Productos[Plazo medio]), 1, 0)"),
    ]
    simple = lambda n: tabla(n[0], [columna(n[1], "text", clave=True)], f'Table.Distinct(Table.SelectColumns(Entregas, {{"{n[1]}"}}))')
    calendario = [columna("Fecha", "date", clave=True, origen="[Date]"), columna("Año", "int", expr="YEAR(Calendario[Fecha])"), columna("Número de mes", "int", True, expr="MONTH(Calendario[Fecha])"),
                  columna("Mes", "text", orden="Número de mes", expr='FORMAT(Calendario[Fecha], "mmm")')]
    tablas = {
        "Entregas": tabla("Entregas", ent, M_ENTREGAS),
        "Espera": tabla("Espera", [columna("Días", "int")] + [columna(n, t, True) for n, t in (("Destino", "text"), ("Transporte", "text"), ("Proveedor", "text"), ("Fecha", "date"), ("Peso", "number"), ("Valor", "number"), ("Flete antes", "number"), ("Flete", "number"), ("Valor por día", "number"), ("Flete en barco", "number"))], M_ESPERA),
        "Tarifario": tabla("Tarifario", [columna("Transporte", "text"), columna("Peso", "number", formato="#,0"), columna("Costo por kilo", "number", formato="#,0.00"), columna("Envíos", "int")], M_TARIFARIO),
        "Destinos": tabla("Destinos", [columna("Destino", "text", clave=True), columna("Latitud", "number", formato="0.0"), columna("Longitud", "number", formato="0.0")], M_DESTINOS),
        "Productos": tabla("Productos", prod, 'Table.Group(Entregas, {"Producto"}, {{"Categoría", each List.Max([Categoría]), type text}})'),
        "Proveedores": simple(("Proveedores", "Proveedor")), "Transportes": simple(("Transportes", "Transporte")),
        "Calendario": tabla("Calendario", calendario, "CALENDAR(DATE(YEAR(MIN(Entregas[Fecha de entrega])), 1, 1), DATE(YEAR(MAX(Entregas[Fecha de entrega])), 12, 31))", "calculated", extra="\tdataCategory: Time\n"),
        "Ventana": tabla("Ventana", [columna("Días", "int", origen="[Días]"), columna("Tramos", "int", origen="[Tramos]")], """
            VAR fin = MAX(Entregas[Fecha de entrega]) + 1
            VAR dias = INT(fin - MAX(MIN(Entregas[Fecha de entrega]), fin - 730))
            RETURN ROW("Días", dias, "Tramos", MAX(1, INT(dias / 30.4375 + 0.5)))""", "calculated", extra="\tisHidden\n"),
        "Palancas": tabla("Palancas", [columna("Orden", "int", True, origen="[Orden]"), columna("Palanca", "text", orden="Orden", origen="[Palanca]")],
                          'DATATABLE("Orden", INTEGER, "Palanca", STRING, {{1, "Juntar envíos"}, {2, "Más barco"}, {3, "Mejor precio"}})', "calculated"),
        "Medidas": tabla("Medidas", [columna("Nada", "int", True, origen="[Nada]")], 'ROW("Nada", 0)', "calculated", medidas()),
    }
    for p in PERILLAS:
        tablas[p[0]] = perilla(*p)
    archivo = lambda n: re.sub(r'[<>:"/\\|?*]', "_", n) + ".tmdl"
    viejos = set((d / "tables").glob("*.tmdl"))
    for n, t in tablas.items():
        (d / "tables" / archivo(n)).write_text(t, encoding="utf-8", newline="\n"); viejos.discard(d / "tables" / archivo(n))
    for v in viejos:
        v.unlink()

    exp = lambda n, m, tipo: f"expression {n} =\n{sangrar(m, 2)}\n\n\tannotation PBI_ResultType = {tipo}\n\n"
    par = lambda n, v: f'expression {n} = "{v}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n\tannotation PBI_ResultType = Text\n\n'
    (d / "expressions.tmdl").write_text(par("Carpeta", str(RAIZ)) + par("Archivo", "datos\\limpio\\entregas.csv") + exp("Lugares", lugares, "Table") + exp("Envios", M_ENVIOS, "Table") + exp("Tarifas", M_TARIFAS, "Table") + exp("CostoPorKilo", M_COSTO, "Function"), encoding="utf-8", newline="\n")
    rel = [("Entregas", "Destino", "Destinos", "Destino"), ("Entregas", "Producto", "Productos", "Producto"), ("Entregas", "Proveedor", "Proveedores", "Proveedor"), ("Entregas", "Transporte", "Transportes", "Transporte"),
           ("Entregas", "Fecha de entrega", "Calendario", "Fecha"), ("Espera", "Destino", "Destinos", "Destino"), ("Espera", "Proveedor", "Proveedores", "Proveedor"), ("Espera", "Transporte", "Transportes", "Transporte"),
           ("Espera", "Fecha", "Calendario", "Fecha")]
    (d / "relationships.tmdl").write_text("".join(f"relationship {a}_{c}\n\tfromColumn: {q(a)}.{q(b)}\n\ttoColumn: {q(c)}.{q(e)}\n\n" for a, b, c, e in rel), encoding="utf-8", newline="\n")
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1601\n\n", encoding="utf-8", newline="\n")
    (d / "model.tmdl").write_text("model Model\n\tculture: es-AR\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: es-AR\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
                                  "annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "".join(f"ref table {q(n)}\n" for n in tablas) + "\n", encoding="utf-8", newline="\n")
    (MODELO / "definition.pbism").write_text(json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}}, indent=2), encoding="utf-8")
    return len(tablas)


if __name__ == "__main__":
    print(escribir_modelo(), "tablas")
