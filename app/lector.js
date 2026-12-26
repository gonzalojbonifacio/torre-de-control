/* Lee la plantilla de una empresa (.xlsx o .csv) dentro del navegador. El archivo no sale de la computadora. */
(function (raiz) {
  "use strict";

  const CAMPOS = {
    pedido: ["pedido", "orden", "orden de compra", "oc", "po", "nro pedido", "numero de pedido"],
    envio: ["envio", "remito", "despacho", "asn"],
    proveedor: ["proveedor", "vendor", "supplier"],
    producto: ["producto", "articulo", "material", "sku", "item", "descripcion"],
    categoria: ["categoria", "familia", "rubro"],
    origen: ["origen", "fabrica", "planta"],
    destino: ["destino", "cliente", "sucursal", "pais", "provincia"],
    modo: ["modo", "transporte", "medio de transporte"],
    tipo: ["tipo", "tipo de compra"],
    fecha_pedido: ["fecha_pedido", "fecha pedido", "fecha de pedido", "fecha de compra"],
    fecha_prometida: ["fecha_prometida", "fecha prometida", "fecha comprometida", "fecha acordada"],
    fecha_entrega: ["fecha_entrega", "fecha entrega", "fecha de entrega", "fecha de recepcion"],
    cantidad: ["cantidad", "unidades", "qty"],
    valor: ["valor", "importe", "total", "monto", "valor total"],
    peso_kg: ["peso_kg", "peso", "peso kg", "kg", "kilos"],
    flete: ["flete", "costo de flete", "costo flete", "costo de envio"],
  };
  const OBLIGATORIOS = ["proveedor", "producto", "destino", "fecha_entrega", "cantidad", "valor"];
  const NOMBRE = { fecha_entrega: "fecha de entrega", fecha_pedido: "fecha de pedido", fecha_prometida: "fecha prometida", peso_kg: "peso" };
  const plano = (t) => String(t == null ? "" : t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9 _]/g, " ").replace(/\s+/g, " ").trim();

  /* ---------- .xlsx: un zip con XML adentro ---------- */
  async function descomprimir(buffer) {
    const v = new DataView(buffer), b = new Uint8Array(buffer), out = {};
    let fin = b.length - 22;
    while (fin >= 0 && v.getUint32(fin, true) !== 0x06054b50) fin--;
    if (fin < 0) throw new Error("El archivo no parece un Excel (.xlsx).");
    let p = v.getUint32(fin + 16, true);
    for (let i = v.getUint16(fin + 10, true); i > 0; i--) {
      const metodo = v.getUint16(p + 10, true), tam = v.getUint32(p + 20, true), ln = v.getUint16(p + 28, true), le = v.getUint16(p + 30, true), lc = v.getUint16(p + 32, true), loc = v.getUint32(p + 42, true);
      const nombre = new TextDecoder().decode(b.subarray(p + 46, p + 46 + ln));
      if (/^xl\/(workbook|sharedStrings|styles)\.xml$|^xl\/_rels\/|^xl\/worksheets\/[^/]+\.xml$/.test(nombre)) {
        const ini = loc + 30 + v.getUint16(loc + 26, true) + v.getUint16(loc + 28, true), datos = b.slice(ini, ini + tam);
        out[nombre] = metodo === 0 ? new TextDecoder().decode(datos)
          : await new Response(new Blob([datos]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).text();
      }
      p += 46 + ln + le + lc;
    }
    return out;
  }
  const columna = (ref) => { let n = 0; for (const c of ref.replace(/\d+/g, "")) n = n * 26 + c.charCodeAt(0) - 64; return n - 1; };

  async function leerXlsx(buffer) {
    const z = await descomprimir(buffer), xml = (t) => new DOMParser().parseFromString(t, "application/xml");
    const texto = (n) => Array.from(n.getElementsByTagName("t")).filter((t) => t.parentNode.nodeName !== "rPh").map((t) => t.textContent).join("");
    const cadenas = z["xl/sharedStrings.xml"] ? Array.from(xml(z["xl/sharedStrings.xml"]).getElementsByTagName("si")).map(texto) : [];
    const rels = {};
    for (const r of xml(z["xl/_rels/workbook.xml.rels"]).getElementsByTagName("Relationship")) rels[r.getAttribute("Id")] = r.getAttribute("Target").replace(/^\/?(xl\/)?/, "xl/");
    const hojas = Array.from(xml(z["xl/workbook.xml"]).getElementsByTagName("sheet")).map((s) => ({ nombre: s.getAttribute("name"), ruta: rels[s.getAttribute("r:id")] }));
    const leer = (h) => Array.from(xml(z[h.ruta]).getElementsByTagName("row")).map((f) => {
      const fila = [];
      for (const c of f.getElementsByTagName("c")) {
        const v = c.getElementsByTagName("v")[0], t = c.getAttribute("t");
        let x = t === "inlineStr" ? texto(c) : v ? v.textContent : "";
        if (t === "s") x = cadenas[+x]; else if (x !== "" && (!t || t === "n")) x = +x;
        fila[columna(c.getAttribute("r"))] = x;
      }
      const limpia = Array.from(fila, (x) => x == null ? "" : x);
      limpia.numero = +f.getAttribute("r") || 0;
      return limpia;
    });
    // Usa la primera hoja que tenga los títulos esperados
    let mejor = null;
    for (const h of hojas) { const t = leer(h), i = buscarTitulos(t); if (i >= 0) { mejor = t.slice(i); break; } mejor = mejor || t; }
    return mejor || [];
  }

  function leerCsv(texto) {
    const t = texto.replace(/^\ufeff/, ""), primera = t.slice(0, t.search(/\r?\n|$/));
    const sep = [";", "\t", ","].map((s) => [s, primera.split(s).length]).sort((a, b) => b[1] - a[1])[0][0];
    const filas = [];
    let fila = [], x = "", com = false;
    for (let i = 0; i < t.length; i++) {
      const c = t[i];
      if (com) { if (c === '"') { if (t[i + 1] === '"') { x += '"'; i++; } else com = false; } else x += c; }
      else if (c === '"') com = true;
      else if (c === sep) { fila.push(x); x = ""; }
      else if (c === "\n" || c === "\r") { if (c === "\r" && t[i + 1] === "\n") i++; fila.push(x); filas.push(fila); fila = []; x = ""; }
      else x += c;
    }
    if (x !== "" || fila.length) { fila.push(x); filas.push(fila); }
    return filas;
  }

  function mapear(titulos) {
    const t = titulos.map(plano), m = {};
    for (const [k, nombres] of Object.entries(CAMPOS)) { const i = t.findIndex((x) => nombres.includes(x)); if (i >= 0) m[k] = i; }
    return m;
  }
  function buscarTitulos(filas) {
    for (let i = 0; i < Math.min(15, filas.length); i++) { const m = mapear(filas[i]); if (OBLIGATORIOS.filter((k) => k in m).length >= 4) return i; }
    return -1;
  }

  function aFecha(x) {
    if (x === "" || x == null) return null;
    if (typeof x === "number") return x > 20000 && x < 80000 ? Math.floor(x) - 25569 : NaN;
    const t = String(x).trim();
    let m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(t), a, me, d;
    if (m) [a, me, d] = [+m[1], +m[2], +m[3]];
    else {
      m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})/.exec(t);
      if (!m) return /^\d{5}(\.\d+)?$/.test(t) ? aFecha(+t) : NaN;
      [d, me, a] = [+m[1], +m[2], +m[3] < 100 ? 2000 + +m[3] : +m[3]];
    }
    const f = new Date(Date.UTC(a, me - 1, d));
    return f.getUTCMonth() === me - 1 && f.getUTCDate() === d ? f.getTime() / 864e5 : NaN;
  }
  function aNumero(x, puntoDecimal) {
    if (typeof x === "number") return x;
    let t = String(x == null ? "" : x).replace(/[^\d.,-]/g, "");
    if (!t) return null;
    const coma = t.lastIndexOf(","), punto = t.lastIndexOf(".");
    if (coma >= 0 && punto >= 0) t = coma > punto ? t.replace(/\./g, "").replace(",", ".") : t.replace(/,/g, "");
    else if (coma >= 0) t = /^-?\d{1,3}(,\d{3}){2,}$/.test(t) ? t.replace(/,/g, "") : t.replace(",", ".");
    else if (!puntoDecimal && /^-?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    return +t;
  }
  const MODOS = [[/charter/, "Avión chárter"], [/avion|aereo|air/, "Avión"], [/barco|marit|ocean|sea|buque/, "Barco"], [/camion|terrestre|truck|ruta/, "Camión"], [/tren|ferro|rail/, "Tren"]];
  const aModo = (x) => { const t = plano(x); if (!t) return "Sin dato"; const m = MODOS.find((y) => y[0].test(t)); return m ? m[1] : String(x).trim(); };

  function interpretar(tabla) {
    const i = buscarTitulos(tabla);
    if (i < 0) throw new Error("No encontré los títulos de las columnas. Usá la plantilla o revisá la primera fila.");
    const m = mapear(tabla[i]), faltan = OBLIGATORIOS.filter((k) => !(k in m));
    if (faltan.length) throw new Error("Faltan estas columnas: " + faltan.map((k) => NOMBRE[k] || k).join(", ") + ".");
    const filas = [], motivos = new Map(), anotar = (t, n) => { const x = motivos.get(t) || []; x.push(n); motivos.set(t, x); };
    let leidas = 0;
    const decimal = {};
    for (const k of ["cantidad", "valor", "peso_kg", "flete"]) decimal[k] = k in m && tabla.slice(i + 1).some((f) => /^-?\d+\.(\d{1,2}|\d{4,})$/.test(String(f[m[k]]).trim()));
    const numero = (k, x) => aNumero(x, decimal[k]);
    tabla.slice(i + 1).forEach((f, j) => {
      if (!f.some((x) => String(x).trim() !== "")) return;
      leidas++;
      const n = f.numero || i + j + 2, g = (k) => k in m ? f[m[k]] : "", txt = (k) => String(g(k) == null ? "" : g(k)).trim();
      const fe = aFecha(g("fecha_entrega")), q = numero("cantidad", g("cantidad")), v = numero("valor", g("valor"));
      if (fe == null || Number.isNaN(fe)) return anotar("sin fecha de entrega válida (no se usa)", n);
      if (!(q > 0)) return anotar("con cantidad vacía o cero (no se usa)", n);
      if (v == null || !(v >= 0)) return anotar("con valor vacío o negativo (no se usa)", n);
      if (!txt("proveedor") || !txt("producto") || !txt("destino")) return anotar("sin proveedor, producto o destino (no se usa)", n);
      let fp = aFecha(g("fecha_pedido")), fc = aFecha(g("fecha_prometida")), kg = numero("peso_kg", g("peso_kg")), fl = numero("flete", g("flete"));
      if (Number.isNaN(fp) || Number.isNaN(fc)) { anotar("con una fecha que no se entiende (se deja vacía)", n); fp = Number.isNaN(fp) ? null : fp; fc = Number.isNaN(fc) ? null : fc; }
      if (fp != null && fp > fe) { anotar("entregadas antes de pedirse (se ignora la fecha de pedido)", n); fp = null; }
      if (!(kg > 0)) kg = null;
      if (fl == null || !(fl >= 0)) fl = null;
      const tipo = /deposito/.test(plano(g("tipo"))) ? "Desde depósito" : "Compra directa";
      filas.push({ pedido: txt("pedido"), envio: txt("envio"), prov: txt("proveedor"), prod: txt("producto"), cat: txt("categoria") || "Sin categoría", ori: txt("origen"),
        dst: txt("destino"), modo: aModo(g("modo")), tipo, fp, fc, fe, q, v, kg, fl });
    });
    if (!filas.length) throw new Error("Ninguna fila se pudo usar: revisá que tengan fecha de entrega, cantidad y valor.");
    return { filas, leidas, avisos: Array.from(motivos, ([texto, n]) => ({ texto, n: n.length, ejemplos: n.slice(0, 3) })), columnas: Object.keys(m), faltan: Object.keys(CAMPOS).filter((k) => !(k in m)) };
  }

  async function leerArchivo(archivo) {
    if (/\.xls$/i.test(archivo.name)) throw new Error("Ese es el formato viejo de Excel (.xls). Guardalo como .xlsx y probá de nuevo.");
    if (/\.xlsx$/i.test(archivo.name)) return interpretar(await leerXlsx(await archivo.arrayBuffer()));
    const b = await archivo.arrayBuffer();
    let t = new TextDecoder("utf-8").decode(b);
    if (t.includes("\ufffd")) t = new TextDecoder("windows-1252").decode(b);
    return interpretar(leerCsv(t));
  }

  raiz.Lector = { leerArchivo, leerXlsx, leerCsv, interpretar, aFecha, aNumero, aModo, plano };
})(typeof window !== "undefined" ? window : globalThis);
