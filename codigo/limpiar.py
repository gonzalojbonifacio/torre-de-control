"""Limpia el archivo original y deja una tabla con las mismas columnas que la plantilla de empresa.

Entrada:  datos/original/SCMS_Delivery_History_Dataset.csv  (no se modifica)
Salida:   datos/limpio/entregas.csv   una fila por línea de pedido
          datos/limpio/calidad.json   qué problema tenía cada campo y qué se hizo
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN = RAIZ / "datos" / "original" / "SCMS_Delivery_History_Dataset.csv"
SALIDA = RAIZ / "datos" / "limpio"

COLUMNAS = ["pedido", "envio", "proveedor", "producto", "categoria", "origen", "destino", "modo", "tipo",
            "fecha_pedido", "fecha_prometida", "fecha_entrega", "cantidad", "valor", "peso_kg", "flete"]

MODO = {"Air": "Avión", "Air Charter": "Avión chárter", "Truck": "Camión", "Ocean": "Barco", "N/A": "Sin dato"}
TIPO = {"Direct Drop": "Compra directa", "From RDC": "Desde depósito"}
CATEGORIA = {"ARV": "Antirretrovirales", "HRDT": "Tests de VIH", "ANTM": "Antimaláricos", "ACT": "Antimaláricos", "MRDT": "Tests de malaria"}
PAIS = {"Afghanistan": "Afganistán", "Belize": "Belice", "Benin": "Benín", "Botswana": "Botsuana", "Cameroon": "Camerún",
        "Congo, DRC": "R. D. del Congo", "Côte d'Ivoire": "Costa de Marfil", "Dominican Republic": "Rep. Dominicana",
        "Ethiopia": "Etiopía", "Guyana": "Guyana", "Haiti": "Haití", "Kazakhstan": "Kazajistán", "Kenya": "Kenia",
        "Kyrgyzstan": "Kirguistán", "Lebanon": "Líbano", "Lesotho": "Lesoto", "Libya": "Libia", "Malawi": "Malaui", "Mali": "Malí",
        "Pakistan": "Pakistán", "Rwanda": "Ruanda", "Sierra Leone": "Sierra Leona", "South Africa": "Sudáfrica",
        "South Sudan": "Sudán del Sur", "Sudan": "Sudán", "Swaziland": "Esuatini", "Tanzania": "Tanzania", "Zimbabwe": "Zimbabue"}
# Nombres largos o repetidos con otra escritura
PROVEEDOR = {
    "SCMS from RDC": "Depósito regional", "Orgenics, Ltd": "Orgenics", "S. BUYS WHOLESALER": "S. Buys",
    "Aurobindo Pharma Limited": "Aurobindo", "AUROBINDO PHARAM (SOUTH AFRICA)": "Aurobindo", "Trinity Biotech, Plc": "Trinity Biotech",
    "ABBVIE LOGISTICS (FORMERLY ABBOTT LOGISTICS BV)": "AbbVie", "ABBOTT LOGISTICS B.V.": "AbbVie",
    "ABBVIE, SRL (FORMALLY ABBOTT LABORATORIES INTERNATIONAL CO.)": "AbbVie", "ABBOTT LABORATORIES (PUERTO RICO)": "Abbott",
    "Abbott GmbH & Co. KG": "Abbott", "PHARMACY DIRECT": "Pharmacy Direct",
    "MYLAN LABORATORIES LTD (FORMERLY MATRIX LABORATORIES)": "Mylan", "HETERO LABS LIMITED": "Hetero", "CIPLA LIMITED": "Cipla",
    "CHEMBIO DIAGNOSTIC SYSTEMS, INC.": "Chembio", "Standard Diagnostics, Inc.": "Standard Diagnostics", "STRIDES ARCOLAB LIMITED": "Strides",
    "SHANGHAI KEHUA BIOENGINEERING CO.,LTD.  (KHB)": "Shanghai Kehua", "MERCK SHARP & DOHME IDEA GMBH (FORMALLY MERCK SHARP & DOHME B.V.)": "MSD",
    "MSD LATIN AMERICA SERVICES, S. DE R.L. DE C.V.": "MSD", "BRISTOL-MYERS SQUIBB": "Bristol-Myers Squibb",
    "LAWRENCE LABORATORIES (SUBSIDIARY OF BRISTOL MYERS SQUIBB)": "Bristol-Myers Squibb", "SWORDS LABORATORIES": "Bristol-Myers Squibb",
    "Orasure Technologies Inc.": "OraSure", "ASPEN PHARMACARE": "Aspen", "EMCURE PHARMACEUTICALS LTD": "Emcure", "JSI R&T INSTITUTE, INC.": "JSI",
    "MICRO LABS LIMITED": "Micro Labs", "BIO-RAD LABORATORIES (FRANCE)": "Bio-Rad", "BIO-RAD LABORATORIES PTY LTD. (SOUTH AFRICA)": "Bio-Rad",
    "Hoffmann-La Roche ltd Basel": "Roche", "GLAXOSMITHKLINE EXPORT LIMITED": "GSK", "IDA FOUNDATION": "IDA Foundation",
    "Premier Medical Corporation Ltd.": "Premier Medical", "SUN PHARMACEUTICAL INDUSTRIES LTD (RANBAXY LABORATORIES LIMITED)": "Ranbaxy",
    "RANBAXY Fine Chemicals LTD.": "Ranbaxy", "JANSSEN SCIENCES IRELAND UC (FORMERLY JANSSEN R&D IRELAND)": "Janssen",
    "NOVARTIS PHARMA SERVICES AG": "Novartis", "GILEAD SCIENCES IRELAND, INC.": "Gilead", "ACCOUN NIGERIA LIMITED": "Acouns Nigeria",
    "ACOUNS NIGERIA LTD": "Acouns Nigeria", "INVERNESS MEDICAL INNOVATIONS SOUTH AFRICA (PTY) LTD": "Inverness",
    "INVERNESS MEDICAL INNOVATIONS HONG KONG LTD": "Inverness"}

REFERENCIA = re.compile(r"See (\S+) \(ID#:(\d+)\)")
NUMERO = re.compile(r"\d+(\.\d+)?")


def fecha(texto: str) -> date | None:
    for formato in ("%d-%b-%y", "%m/%d/%y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    return None


def numero(texto: str) -> float | None:
    return float(texto) if NUMERO.fullmatch(texto) else None


def nombre_proveedor(texto: str) -> str:
    if texto in PROVEEDOR:
        return PROVEEDOR[texto]
    corto = re.sub(r"\s*\(.*?\)", "", texto)
    corto = re.sub(r",?\s+(ltd|limited|inc|plc|p\.l\.c|b\.v|bv|s\.a|gmbh|a/s|llc|e\.v)\.?$", "", corto, flags=re.I)
    return corto.strip(" ,.").title() if corto.isupper() else corto.strip(" ,.")


def nombre_producto(texto: str) -> str:
    t = re.sub(r"\s+", " ", texto).strip()
    t = re.sub(r"^#\d+\*\*\s*", "", t)  # código interno pegado adelante, en 5 productos
    for a, b in ((r",? ?(\[co-blister\])", " (blíster)"), (r", (film-coated )?tablets?", ""), (r", capsules?", " cáps."), (r", chewable/dispersible tablets?", " disp."),
                 (r", oral solution", " sol. oral"), (r", oral suspension", " susp. oral"), (r", oral powder", " polvo oral"), (r", bottle", ""), (r", (\d+) (Tabs?|Caps?)\b", r" ×\1"),
                 (r", (\d+) Tests\b", r" ×\1"), (r", (\d+) ?ml\b", r" \1 ml"), (r"(\d)mg\b", r"\1 mg"), (r"(\d)ml\b", r"\1 ml")):
        t = re.sub(a, b, t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" ,")


def repartir(total: float, pesos: list[float]) -> list[float]:
    """Reparte en centavos por mayor resto, para que la suma dé exacta."""
    cent = round(total * 100)
    if sum(pesos) <= 0:
        pesos = [1.0] * len(pesos)
    suma = sum(pesos)
    exactos = [cent * p / suma for p in pesos]
    piso = [int(x) for x in exactos]
    orden = sorted(range(len(pesos)), key=lambda i: exactos[i] - piso[i], reverse=True)
    for i in orden[: cent - sum(piso)]:
        piso[i] += 1
    return [x / 100 for x in piso]


def compartido(filas: list[dict], columna: str) -> tuple[list[float | None], Counter, float]:
    """Resuelve 'See DN-304 (ID#:10589)': el importe está en otra fila y es de todo el envío."""
    por_id = {f["ID"]: f for f in filas}
    grupos: dict[str, list[int]] = defaultdict(list)
    estado: Counter = Counter()
    for i, f in enumerate(filas):
        m = REFERENCIA.fullmatch(f[columna])
        cabecera = m[2] if m else f["ID"]
        if m:
            estado["referencia"] += 1
            assert por_id[cabecera]["ASN/DN #"] == m[1]
        grupos[cabecera].append(i)
    salida: list[float | None] = [None] * len(filas)
    total = 0.0
    for cabecera, idx in grupos.items():
        texto = por_id[cabecera][columna]
        valor = numero(texto)
        if valor is None:
            estado[texto] += len(idx)
            continue
        total += valor
        for i, parte in zip(idx, repartir(valor, [float(filas[i]["Line Item Value"]) for i in idx])):
            salida[i] = parte
    return salida, estado, total


def main() -> None:
    filas = list(csv.DictReader(ORIGEN.open(encoding="utf-8-sig")))
    peso, estado_peso, total_peso = compartido(filas, "Weight (Kilograms)")
    flete, estado_flete, total_flete = compartido(filas, "Freight Cost (USD)")
    limpias, invertidas = [], 0
    for i, f in enumerate(filas):
        pedido, entrega = fecha(f["PO Sent to Vendor Date"]), fecha(f["Delivered to Client Date"])
        if pedido and entrega < pedido:
            pedido, invertidas = None, invertidas + 1
        limpias.append({
            "pedido": f["PO / SO #"], "envio": f["ASN/DN #"], "proveedor": nombre_proveedor(f["Vendor"]),
            "producto": nombre_producto(f["Item Description"]), "categoria": CATEGORIA[f["Product Group"]],
            "origen": f["Manufacturing Site"].strip(), "destino": PAIS.get(f["Country"], f["Country"]),
            "modo": MODO[f["Shipment Mode"]], "tipo": TIPO[f["Fulfill Via"]],
            "fecha_pedido": pedido or "", "fecha_prometida": fecha(f["Scheduled Delivery Date"]), "fecha_entrega": entrega,
            "cantidad": int(f["Line Item Quantity"]), "valor": float(f["Line Item Value"]),
            "peso_kg": "" if peso[i] is None else peso[i], "flete": "" if flete[i] is None else flete[i]})

    # Lo que no puede cambiar al limpiar
    assert len(limpias) == len(filas)
    assert abs(sum(x["valor"] for x in limpias) - sum(float(f["Line Item Value"]) for f in filas)) < 0.01
    assert abs(sum(x["flete"] or 0 for x in limpias) - total_flete) < 0.01
    assert abs(sum(x["peso_kg"] or 0 for x in limpias) - total_peso) < 0.01

    SALIDA.mkdir(parents=True, exist_ok=True)
    with (SALIDA / "entregas.csv").open("w", encoding="utf-8-sig", newline="") as a:
        w = csv.DictWriter(a, COLUMNAS)
        w.writeheader()
        w.writerows(limpias)
    calidad = {
        "filas": len(filas), "columnas": len(filas[0]), "ids_repetidos": len(filas) - len({f["ID"] for f in filas}),
        "flete_en_otra_fila": estado_flete["referencia"], "peso_en_otra_fila": estado_peso["referencia"],
        "flete_incluido_en_precio": estado_flete["Freight Included in Commodity Cost"],
        "flete_facturado_aparte": estado_flete["Invoiced Separately"],
        "peso_sin_cargar": estado_peso["Weight Captured Separately"],
        "sin_fecha_de_pedido": sum(not x["fecha_pedido"] for x in limpias), "fechas_invertidas": invertidas,
        "sin_fecha_directas": sum(f["PO Sent to Vendor Date"] == "Date Not Captured" for f in filas),
        "sin_modo": sum(x["modo"] == "Sin dato" for x in limpias), "valor_cero": sum(x["valor"] == 0 for x in limpias),
        "proveedores_original": len({f["Vendor"] for f in filas}), "proveedores_unificados": len({x["proveedor"] for x in limpias}),
        "productos_original": len({f["Item Description"] for f in filas}), "productos": len({x["producto"] for x in limpias}),
        "valor_total": round(sum(x["valor"] for x in limpias), 2), "flete_total": round(total_flete, 2), "peso_total": round(total_peso)}
    (SALIDA / "calidad.json").write_text(json.dumps(calidad, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(calidad, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
