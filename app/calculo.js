/* Cálculos de la torre de control. Funciones puras: reciben filas y devuelven números.
   codigo/calculo.py repite las mismas cuentas aparte, y las pruebas comparan las dos. */
(function (raiz) {
  "use strict";

  const SIN_COSTA = new Set(["Afganistán", "Botsuana", "Burkina Faso", "Burundi", "Esuatini", "Etiopía", "Kazajistán", "Kirguistán", "Lesoto",
    "Malaui", "Malí", "Ruanda", "Sudán del Sur", "Uganda", "Zambia", "Zimbabue", "Bolivia", "Paraguay"]);
  const DEPOSITO = "Depósito regional"; // lo que sale del depósito propio no es de un proveedor
  const CORTES = [0, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 20000, Infinity];

  const suma = (l, f) => { let s = 0; for (const x of l) s += f ? f(x) : x; return s; };
  const media = (l) => suma(l) / l.length;
  const desvio = (l) => { const m = media(l); return Math.sqrt(suma(l, (x) => (x - m) ** 2) / l.length); };
  const percentil = (l, p) => {
    const o = Float64Array.from(l).sort(), i = (o.length - 1) * p / 100, a = Math.floor(i);
    return a + 1 < o.length ? o[a] + (o[a + 1] - o[a]) * (i - a) : o[a];
  };
  const mediana = (l) => percentil(l, 50);
  const agrupar = (l, clave) => {
    const g = new Map();
    for (const x of l) { const k = clave(x); const y = g.get(k); if (y) y.push(x); else g.set(k, [x]); }
    return g;
  };
  const distintos = (l, f) => new Set(l.map(f)).size;
  const anioDe = (d) => new Date(d * 864e5).getUTCFullYear();
  const mesDe = (d) => { const f = new Date(d * 864e5); return f.getUTCFullYear() * 12 + f.getUTCMonth(); };

  /* Inversa de la normal estándar (Acklam, con un paso de corrección) */
  function zeta(p) {
    const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239],
      b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572],
      c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783],
      d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
    const cola = (q) => (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
    if (p < 0.02425) return cola(Math.sqrt(-2 * Math.log(p)));
    if (p > 1 - 0.02425) return -cola(Math.sqrt(-2 * Math.log(1 - p)));
    const q = p - 0.5, r = q * q;
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
  }

  function resumen(filas) {
    const atraso = filas.filter((f) => f.fc != null).map((f) => f.fe - f.fc), tarde = atraso.filter((a) => a > 0);
    const plazo = filas.filter((f) => f.fp != null).map((f) => f.fe - f.fp);
    const con = filas.filter((f) => f.fl != null), pes = con.filter((f) => f.kg);
    const flete = suma(con, (f) => f.fl), vcon = suma(con, (f) => f.v), kg = suma(pes, (f) => f.kg);
    return {
      n: filas.length, valor: suma(filas, (f) => f.v), destinos: distintos(filas, (f) => f.dst), proveedores: distintos(filas.filter((f) => f.prov !== DEPOSITO), (f) => f.prov),
      productos: distintos(filas, (f) => f.prod), tarde: atraso.length ? tarde.length / atraso.length : null,
      exacto: atraso.length ? atraso.filter((a) => a === 0).length / atraso.length : null, atraso: tarde.length ? media(tarde) : 0,
      flete, flete_valor: vcon ? flete / vcon : null, usd_kg: kg ? suma(pes, (f) => f.fl) / kg : null, plazo_n: plazo.length,
      plazo_med: plazo.length ? mediana(plazo) : null, plazo_p10: plazo.length ? percentil(plazo, 10) : null,
      plazo_p90: plazo.length ? percentil(plazo, 90) : null, plazo_desv: plazo.length ? desvio(plazo) : null,
    };
  }

  /* Un envío es todo lo que un proveedor manda a un destino, por el mismo transporte, el mismo día. */
  function envios(filas) {
    const out = [];
    for (const l of agrupar(filas.filter((f) => f.fl != null && f.kg != null), (f) => f.dst + "|" + f.modo + "|" + f.prov + "|" + f.fe).values()) {
      const fl = suma(l, (f) => f.fl), kg = suma(l, (f) => f.kg), { dst, modo, prov, fe } = l[0];
      if (fl > 0 && kg > 0) out.push({ dst, modo, prov, fe, fl, kg, v: suma(l, (f) => f.v) });
    }
    return out;
  }

  /* Costo por kilo según el peso, por transporte: mediana de cada tramo, sin dejar que suba con el peso. */
  function tarifarios(env) {
    const out = {};
    for (const [modo, l] of agrupar(env, (e) => e.modo)) {
      const puntos = [];
      for (let i = 0; i < CORTES.length - 1; i++) {
        const tramo = l.filter((e) => e.kg >= CORTES[i] && e.kg < CORTES[i + 1]);
        if (tramo.length < 8) continue;
        const u = mediana(tramo.map((e) => e.fl / e.kg)), previo = puntos[puntos.length - 1];
        puntos.push([mediana(tramo.map((e) => e.kg)), previo ? Math.min(u, previo[1]) : u, tramo.length]);
      }
      if (puntos.length >= 2) out[modo] = { puntos, n: l.length, max: percentil(l.map((e) => e.kg), 99) };
    }
    return out;
  }

  function tarifa(t, kg) {
    const p = t.puntos;
    if (kg <= p[0][0]) return p[0][1];
    for (let i = 1; i < p.length; i++) {
      if (kg <= p[i][0]) {
        const r = Math.log(kg / p[i - 1][0]) / Math.log(p[i][0] / p[i - 1][0]);
        return Math.exp(Math.log(p[i - 1][1]) + r * Math.log(p[i][1] / p[i - 1][1]));
      }
    }
    return p[p.length - 1][1];
  }

  /* Junta envíos de igual proveedor, destino y transporte que salen dentro de `dias` días. */
  function consolidar(env, tar, dias, tasa) {
    const juntos = [];
    let espera = 0;
    for (const grupo of agrupar(env, (e) => e.dst + "|" + e.modo + "|" + e.prov).values()) {
      const t = tar[grupo[0].modo], l = grupo.slice().sort((a, b) => a.fe - b.fe);
      if (!t || dias <= 0) { for (const e of l) juntos.push({ ...e, n: 1 }); continue; }
      const lotes = [];
      let peso = 0;
      for (const e of l) {
        const lote = lotes[lotes.length - 1];
        if (!lote || e.fe - lote[0].fe > dias || peso + e.kg > t.max) { lotes.push([e]); peso = e.kg; } else { lote.push(e); peso += e.kg; }
      }
      for (const lote of lotes) {
        const kg = suma(lote, (e) => e.kg), fl = suma(lote, (e) => e.fl), sale = lote[lote.length - 1].fe;
        espera += suma(lote, (e) => e.v * (sale - e.fe)) * tasa / 365;
        const escala = kg * tarifa(t, kg) / suma(lote, (e) => e.kg * tarifa(t, e.kg));
        juntos.push({ dst: lote[0].dst, modo: lote[0].modo, prov: lote[0].prov, fe: sale, kg, fl: fl * escala, v: suma(lote, (e) => e.v), n: lote.length });
      }
    }
    const antes = suma(env, (e) => e.fl), despues = suma(juntos, (e) => e.fl);
    return { envios: juntos, n: juntos.length, antes, despues, ahorro: antes - despues, espera, neto: antes - despues - espera };
  }

  /* Lo que se ahorra si los envíos por avión que pueden ir por mar van en barco. */
  function barco(juntos, tar, extra, tasa) {
    const a = tar["Avión"], o = tar["Barco"];
    let n = 0, ahorro = 0, flete = 0;
    if (a && o) for (const e of juntos) {
      if (e.modo !== "Avión" || SIN_COSTA.has(e.dst) || e.kg < o.puntos[0][0] || e.kg > o.max) continue;
      const neto = e.fl * (1 - tarifa(o, e.kg) / tarifa(a, e.kg)) - e.v * extra * tasa / 365;
      if (neto > 0) { n++; ahorro += neto; flete += e.fl; }
    }
    return { n, ahorro, flete, posible: !!(a && o) };
  }

  /* Mismo producto y trimestre, comprado a dos proveedores o más: cuánto cuesta no elegir el más barato. */
  function precios(filas) {
    const casos = [];
    let base = 0, ahorro = 0;
    const directas = filas.filter((f) => f.tipo !== "Desde depósito" && f.v > 0 && f.q > 0);
    for (const l of agrupar(directas, (f) => f.prod + "|" + Math.floor(mesDe(f.fe) / 3)).values()) {
      const total = suma(l, (f) => f.q), p = [];
      for (const [prov, x] of agrupar(l, (f) => f.prov)) {
        const q = suma(x, (f) => f.q);
        if (q >= 0.1 * total) p.push({ prov, precio: suma(x, (f) => f.v) / q, q });
      }
      if (p.length < 2) continue;
      const mejor = Math.min(...p.map((x) => x.precio)), a = suma(p, (x) => (x.precio - mejor) * x.q);
      base += suma(p, (x) => x.precio * x.q);
      ahorro += a;
      const m = mesDe(l[0].fe);
      casos.push({ prod: l[0].prod, anio: Math.floor(m / 12), tri: Math.floor((m % 12) / 3) + 1, ahorro: a, mejor, precios: p });
    }
    return { base, ahorro, casos: casos.sort((x, y) => y.ahorro - x.ahorro) };
  }

  function stock(filas, k) {
    const o = Object.assign({ servicio: 0.95, tasa: 0.2, orden: 500, dem: 1, plazo: 1, variab: 1, meses: 24 }, k);
    if (!filas.length) return [];
    let fin = -Infinity, primero = Infinity;
    for (const f of filas) { if (f.fe > fin) fin = f.fe; if (f.fe < primero) primero = f.fe; }
    fin += 1;
    const ini = Math.max(primero, fin - Math.floor(o.meses * 30.4375)), tramos = Math.max(1, Math.round((fin - ini) / 30.4375)), largo = (fin - ini) / tramos;
    const z = zeta(o.servicio), todos = filas.filter((f) => f.fp != null).map((f) => f.fe - f.fp), out = [];
    for (const [prod, l] of agrupar(filas, (f) => f.prod)) {
      const r = l.filter((f) => f.fe >= ini), q = suma(r, (f) => f.q);
      if (q <= 0 || distintos(r, (f) => f.fe) < 6) continue;
      const serie = new Array(tramos).fill(0);
      for (const f of r) serie[Math.min(tramos - 1, Math.floor((f.fe - ini) / largo))] += f.q;
      let lt = l.filter((f) => f.fp != null).map((f) => f.fe - f.fp);
      if (lt.length < 10) lt = todos;
      if (!lt.length) continue;
      const c = suma(r, (f) => f.v) / q, d = q / (fin - ini) * o.dem, sd = desvio(serie) / Math.sqrt(largo) * o.dem;
      const L = media(lt) * o.plazo, sl = desvio(lt) * o.plazo * o.variab, ss = z * Math.sqrt(L * sd ** 2 + d ** 2 * sl ** 2);
      const eoq = c > 0 ? Math.sqrt(2 * d * 365 * o.orden / (o.tasa * c)) : 0;
      out.push({ prod, d, sd, L, sl, c, ss, rop: d * L + ss, eoq, capital: (ss + eoq / 2) * c, solo_dem: z * Math.sqrt(L) * sd * c, gasto: q * c / (fin - ini) * 365 });
    }
    return out.sort((x, y) => y.gasto - x.gasto);
  }

  function tanteador(filas, pesos, minimo) {
    const w = pesos || [30, 25, 25, 20], min = minimo || 20, indice = new Map(), out = [];
    for (const c of precios(filas).casos) for (const x of c.precios) {
      const i = indice.get(x.prov) || [0, 0];
      i[0] += x.precio * x.q; i[1] += c.mejor * x.q;
      indice.set(x.prov, i);
    }
    for (const [prov, l] of agrupar(filas.filter((f) => f.tipo !== "Desde depósito"), (f) => f.prov)) {
      const lt = l.filter((f) => f.fp != null).map((f) => f.fe - f.fp), con = l.filter((f) => f.fc != null);
      if (l.length < min || lt.length < min || !con.length) continue;
      const i = indice.get(prov);
      out.push({ prov, n: l.length, valor: suma(l, (f) => f.v), atiempo: con.filter((f) => f.fe <= f.fc).length / con.length, plazo: mediana(lt),
        variab: media(lt) ? desvio(lt) / media(lt) : 0, precio: i ? i[0] / i[1] : null });
    }
    const nota = (k, menos) => {
      const v = out.map((x) => x[k]).filter((x) => x != null), a = Math.min(...v), b = Math.max(...v);
      return (x) => x == null ? 50 : a === b ? 100 : 100 * (menos ? b - x : x - a) / (b - a);
    };
    const claves = ["atiempo", "plazo", "variab", "precio"], f = claves.map((k, i) => nota(k, i > 0)), total = suma(w) || 1;
    for (const x of out) { x.notas = claves.map((k, i) => f[i](x[k])); x.nota = suma(x.notas.map((n, i) => n * w[i])) / total; }
    return out.sort((x, y) => y.nota - x.nota);
  }

  /* Todo junto: qué queda en plata al mover las perillas. */
  function simular(filas, k, previo) {
    const p = previo || preparar(filas), alza = 1 + (k.tarifas || 0);
    const con = consolidar(p.env, p.tar, k.dias, k.tasa / alza), mar = barco(con.envios, p.tar, k.extra, k.tasa / alza);
    const logro = k.logro == null ? 1 : k.logro, base = { servicio: 0.95, tasa: k.tasa, orden: k.orden, meses: 24 };
    const antes = stock(filas, base), despues = stock(filas, { ...base, servicio: k.servicio, dem: k.dem, plazo: k.plazo, variab: k.variab });
    const juntar = con.neto * alza * logro, enBarco = mar.ahorro * alza * k.barco * logro, precio = p.pre.ahorro * k.precio * logro;
    return { con, mar, juntar, enBarco, precio, total: juntar + enBarco + precio, flete: con.antes * alza, alzaFlete: con.antes * (alza - 1),
      stockAntes: suma(antes, (x) => x.capital), stockDespues: suma(despues, (x) => x.capital), soloDemanda: suma(despues, (x) => x.solo_dem), detalle: despues };
  }
  function preparar(filas) { const env = envios(filas); return { env, tar: tarifarios(env), pre: precios(filas) }; }

  raiz.Calculo = { suma, media, mediana, desvio, percentil, agrupar, distintos, anioDe, mesDe, zeta, resumen, envios, tarifarios, tarifa, consolidar, barco,
    precios, stock, tanteador, simular, preparar, SIN_COSTA };
})(typeof window !== "undefined" ? window : globalThis);
