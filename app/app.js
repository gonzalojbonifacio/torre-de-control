(function () {
  "use strict";
  const C = window.Calculo, $ = (id) => document.getElementById(id);
  const AZUL = "#257de0", NARANJA = "#f47230", VERDE = "#00b894", AMARILLO = "#f2a600", GRIS = "#b4bfcd", TINTA = "#16202e", TINTA2 = "#57647a", LINEA = "#e4e9f0";
  const COLOR_MODO = { "Avión": AZUL, "Camión": NARANJA, "Barco": VERDE, "Avión chárter": AMARILLO };
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- formato ---------- */
  const nf = (d) => new Intl.NumberFormat("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const num = (x, d = 0) => x == null || !isFinite(x) ? "s/d" : nf(d).format(x);
  const pct = (x, d = 0) => x == null || !isFinite(x) ? "s/d" : num(100 * x, d) + " %";
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  function plata(x) {
    if (x == null || !isFinite(x)) return "s/d";
    const a = Math.abs(x), s = x < 0 ? "−" : "", m = E.moneda + " ";
    if (a >= 1e8) return s + m + num(a / 1e6) + " M";
    if (a >= 1e6) return s + m + num(a / 1e6, 1) + " M";
    if (a >= 1e4) return s + m + num(a / 1e3) + " mil";
    return s + m + num(a, a < 100 ? 2 : 0);
  }
  const corto = (t, n) => t.length > n ? t.slice(0, n - 1).trim() + "…" : t;
  const fecha = (d) => new Date(d * 864e5).toLocaleDateString("es-AR", { timeZone: "UTC", month: "short", year: "numeric" });

  /* ---------- datos ---------- */
  function abrirReales() {
    const D = window.DATOS, n = D.fe.length, filas = new Array(n), de = (k, i) => D[k].lista[D[k].i[i]], dia = (x) => x == null ? null : x + D.base;
    for (let i = 0; i < n; i++) filas[i] = { prov: de("prov", i), prod: de("prod", i), cat: de("cat", i), ori: de("ori", i), dst: de("dst", i), modo: de("modo", i), tipo: de("tipo", i),
      fp: dia(D.fp[i]), fc: dia(D.fc[i]), fe: dia(D.fe[i]), q: D.q[i], v: D.v[i], kg: D.kg[i], fl: D.fl[i] };
    return filas;
  }
  const REAL = { filas: abrirReales(), nombre: "Medicamentos para 43 países, 2006 a 2015", moneda: "USD", real: true };
  let E = REAL, F = REAL.filas, previo = null, vista = "panorama";
  const filtro = { anio: "", dst: "", prov: "", modo: "" };

  /* ---------- perillas ---------- */
  const cambio = (x) => x === 1 ? "igual" : (x > 1 ? "+" : "−") + num(Math.abs(x - 1) * 100) + " %";
  const PERILLAS = {
    dias: { t: "Esperar para juntar envíos", min: 0, max: 90, paso: 1, def: 21, f: (x) => x === 0 ? "no esperar" : x + (x === 1 ? " día" : " días") },
    barco: { t: "Pasar de avión a barco", min: 0, max: 1, paso: 0.05, def: 0.5, f: (x) => pct(x), s: "De los envíos que pueden ir por mar" },
    precio: { t: "Comprar al proveedor más barato", min: 0, max: 1, paso: 0.05, def: 0.5, f: (x) => pct(x), s: "Cuando dos venden el mismo producto" },
    logro: { t: "Cuánto se logra en la práctica", min: 0.1, max: 1, paso: 0.05, def: 0.7, f: (x) => pct(x), s: "Siempre es menos que en la planilla" },
    tarifas: { t: "Tarifas de flete", min: -0.3, max: 1, paso: 0.05, def: 0, f: (x) => cambio(1 + x) },
    dem: { t: "Demanda", min: 0.5, max: 2, paso: 0.05, def: 1, f: cambio },
    plazo: { t: "Plazo de entrega", min: 0.4, max: 2, paso: 0.05, def: 1, f: cambio },
    variab: { t: "Variación de los plazos", min: 0.2, max: 2, paso: 0.05, def: 1, f: cambio, s: "Menos variación es un proveedor más confiable" },
    servicio: { t: "Pedidos que querés cumplir con stock", min: 0.8, max: 0.995, paso: 0.005, def: 0.95, f: (x) => pct(x, 1) },
    tasa: { t: "Costo anual de la plata parada", min: 0.05, max: 0.8, paso: 0.01, def: 0.2, f: (x) => pct(x), s: "Interés, depósito y vencimientos" },
    extra: { t: "Días extra que tarda el barco", min: 10, max: 60, paso: 1, def: 30, f: (x) => x + " días" },
    orden: { t: "Costo de hacer un pedido", min: 50, max: 5000, paso: 50, def: 500, f: (x) => plata(x) },
  };
  const K = {}, PESOS = { atiempo: 30, plazo: 25, variab: 25, precio: 20 };
  const reiniciar = () => { for (const k in PERILLAS) K[k] = PERILLAS[k].def; };
  reiniciar();
  const CASOS = [["Recomendado", {}], ["No cambiar nada", { dias: 0, barco: 0, precio: 0 }], ["Suben los fletes 40 %", { tarifas: 0.4 }], ["Se corta una ruta", { plazo: 1.5, variab: 1.5 }],
    ["Crece la demanda 30 %", { dem: 1.3 }], ["Proveedores más confiables", { variab: 0.5 }]];

  function perilla(k, alMover) {
    const p = PERILLAS[k], d = document.createElement("div");
    d.className = "perilla";
    d.innerHTML = `<label for="${alMover.id}-${k}">${p.t}</label><output data-k="${k}"></output><input type="range" id="${alMover.id}-${k}" data-k="${k}" min="${p.min}" max="${p.max}" step="${p.paso}">${p.s ? `<small>${p.s}</small>` : ""}`;
    d.querySelector("input").addEventListener("input", (e) => { K[k] = +e.target.value; pedir(); });
    return d;
  }
  function pintarPerillas() {
    document.querySelectorAll("input[data-k]").forEach((i) => { const k = i.dataset.k; i.value = K[k]; i.setAttribute("aria-valuetext", PERILLAS[k].f(K[k])); });
    document.querySelectorAll("output[data-k]").forEach((o) => { o.textContent = PERILLAS[o.dataset.k].f(K[o.dataset.k]); });
  }
  let turno = 0;
  const pedir = () => { if (!turno) turno = requestAnimationFrame(() => { turno = 0; dibujar(); }); };

  /* ---------- gráficos ---------- */
  const G = new Map();
  function grafico(id, op, clic) {
    const el = $(id);
    if (!op || op.vacio) {
      if (G.has(id)) { G.get(id).dispose(); G.delete(id); }
      el.classList.add("vacio");
      el.textContent = op ? op.vacio : "No hay datos para mostrar.";
      return;
    }
    if (!G.has(id)) { el.classList.remove("vacio"); el.textContent = ""; const g = echarts.init(el, null, { renderer: id === "g-mapa" ? "canvas" : "svg" }); G.set(id, g); }
    const g = G.get(id);
    g.off("click");
    if (clic) g.on("click", clic);
    g.setOption({ animation: !quieto, animationDuration: 350, textStyle: { fontFamily: 'system-ui, "Segoe UI", sans-serif', color: TINTA2 }, ...op }, true);
  }
  new ResizeObserver(() => G.forEach((g) => { if (g.getDom().offsetWidth) g.resize(); })).observe(document.body);

  const flota = (extra) => ({ backgroundColor: "#fff", borderColor: "#cfd8e4", textStyle: { color: TINTA, fontSize: 14 }, confine: true, ...extra });
  const ejeX = (data, extra) => ({ type: "category", data, axisLine: { lineStyle: { color: "#c2cbd7" } }, axisTick: { show: false }, axisLabel: { color: TINTA2, fontSize: 13, ...(extra || {}) } });
  const ejeY = (f, extra) => ({ type: "value", splitLine: { lineStyle: { color: LINEA } }, axisLabel: { color: TINTA2, fontSize: 13, formatter: f }, ...extra });
  const marco = (e) => ({ left: 8, right: 14, top: 18, bottom: 6, containLabel: true, ...e });
  const leyenda = { top: 0, left: 0, itemWidth: 12, itemHeight: 12, textStyle: { color: TINTA2, fontSize: 13 }, icon: "roundRect" };
  const barra = (color, extra) => ({ type: "bar", barMaxWidth: 34, itemStyle: { color, borderRadius: [4, 4, 0, 0] }, ...extra });
  const rotulo = (p, f) => p.map((x) => `${x.marker}${esc(x.seriesName)}: <b>${f(x.value)}</b>`).join("<br>");

  function tabla(id, titulos, filas, izq) {
    $(id).innerHTML = `<table><thead><tr>${titulos.map((t, i) => `<th${izq && izq.includes(i) ? ' class="izq"' : ""}>${t}</th>`).join("")}</tr></thead><tbody>${filas.map((f) => `<tr>${f.map((x, i) => `<td${izq && izq.includes(i) ? ' class="izq"' : ""}>${x}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }

  /* ---------- mapa ---------- */
  echarts.registerMap("mundo", window.Lugares.geojson(window.MUNDO));
  function mapa() {
    const lugar = (t) => window.Lugares.buscar(t), fab = (t) => (E.real && window.DATOS.fabricas[t]) || lugar(t);
    const dst = [], ori = new Map(), rutas = [], codigos = new Set();
    for (const [k, l] of C.agrupar(F, (f) => f.dst)) { const p = lugar(k); if (p) { dst.push({ name: k, value: [p[1], p[0], C.suma(l, (f) => f.v)] }); if (p[2]) codigos.add(p[2]); } }
    for (const l of C.agrupar(F, (f) => f.ori + "|" + f.dst).values()) {
      const a = fab(l[0].ori), b = lugar(l[0].dst), v = C.suma(l, (f) => f.v);
      if (!a || !b) continue;
      const k = a[0] + "," + a[1], x = ori.get(k) || { name: l[0].ori, value: [a[1], a[0], 0] };
      x.value[2] += v; ori.set(k, x);
      rutas.push({ name: l[0].ori + " → " + l[0].dst, v, coords: [[a[1], a[0]], [b[1], b[0]]] });
    }
    rutas.sort((a, b) => b.v - a.v);
    const top = rutas.slice(0, 120), max = Math.max(1, ...top.map((r) => r.v)), maxD = Math.max(1, ...dst.map((d) => d.value[2])), maxO = Math.max(1, ...Array.from(ori.values(), (d) => d.value[2]));
    for (const r of top) r.lineStyle = { width: 0.5 + 2.2 * Math.sqrt(r.v / max), opacity: 0.12 + 0.6 * Math.sqrt(r.v / max) };
    const puntos = dst.concat(Array.from(ori.values())), chico = innerWidth < 960;
    let vista = { center: chico ? [22, 12] : [-42, 11], zoom: 1.2 };
    if (puntos.length && !E.real) {
      const x = puntos.map((p) => p.value[0]), y = puntos.map((p) => p.value[1]), ax = Math.max(12, Math.max(...x) - Math.min(...x)), ay = Math.max(12, Math.max(...y) - Math.min(...y));
      const z = Math.min(8, Math.max(1.12, Math.min(300 / ax, 120 / ay) * 0.7));
      vista = { center: [(Math.max(...x) + Math.min(...x)) / 2 - (chico ? 0 : ax * 0.25), (Math.max(...y) + Math.min(...y)) / 2], zoom: z };
    }
    grafico("g-mapa", {
      animation: false,
      tooltip: flota({ trigger: "item", formatter: (p) => p.seriesType === "lines" ? `${esc(p.data.name)}<br><b>${plata(p.data.v)}</b>` : `${esc(p.name)}<br><b>${plata(p.value[2])}</b>` }),
      geo: { map: "mundo", roam: false, silent: true, ...vista, itemStyle: { areaColor: "#1b2d49", borderColor: "#0e1a2c", borderWidth: 0.7 }, emphasis: { disabled: true },
        regions: Array.from(codigos, (name) => ({ name, itemStyle: { areaColor: "#2a4a78" } })) },
      series: [
        { type: "lines", coordinateSystem: "geo", data: top, zlevel: 1, lineStyle: { color: "#f58a51", curveness: 0.22 }, emphasis: { lineStyle: { opacity: 1, width: 3 } } },
        { type: "scatter", coordinateSystem: "geo", zlevel: 2, data: Array.from(ori.values()), symbolSize: (v) => 5 + 9 * Math.sqrt(v[2] / maxO), itemStyle: { color: "#f58a51", borderColor: "#0c1524", borderWidth: 1.5 } },
        { type: "scatter", coordinateSystem: "geo", zlevel: 2, data: dst, symbolSize: (v) => 6 + 20 * Math.sqrt(v[2] / maxD), itemStyle: { color: "#5aa6f5", opacity: 0.9, borderColor: "#0c1524", borderWidth: 1.5 } },
        { type: "lines", coordinateSystem: "geo", zlevel: 3, silent: true, data: quieto ? [] : top.slice(0, 60).map((r) => ({ coords: r.coords })), lineStyle: { width: 0, opacity: 0, curveness: 0.22 },
          effect: { show: true, period: 6, delay: (i) => (i * 1373) % 6000, trailLength: 0.25, symbolSize: 3, color: "#ffd2b5" } },
      ],
    }, (p) => { if (p.seriesIndex === 2) filtrar("dst", p.name); });
  }

  /* ---------- vistas ---------- */
  const directas = () => F.filter((f) => f.tipo !== "Desde depósito");
  const curvaEspera = () => {
    const alza = 1 + K.tarifas, out = [];
    for (let d = 0; d <= 90; d += 3) out.push([d, C.consolidar(previo.env, previo.tar, d, K.tasa / alza).neto * alza]);
    return out;
  };
  const optimo = (cur) => cur.reduce((a, b) => b[1] > a[1] ? b : a);
  const anios = () => Math.max(1, (Math.max(...F.map((f) => f.fe)) - Math.min(...F.map((f) => f.fe)) + 1) / 365.25);
  /* Compara un envío chico con uno grande en el transporte más usado */
  function brecha() {
    const t = Object.entries(previo.tar).filter(([m]) => m in COLOR_MODO && m !== "Avión chárter").sort((a, b) => b[1].n - a[1].n)[0];
    if (!t) return null;
    const p = t[1].puntos, g = p[p.length - 1], c = p[0];
    return { modo: t[0], chico: c, grande: g, veces: c[1] / g[1] };
  }

  function cabecera() {
    const r = C.resumen(F);
    $("caso").textContent = E.real ? "Caso real: " + E.nombre : E.nombre;
    $("t-titulo").textContent = `${num(r.n)} entregas${E.real ? " reales" : ""} a ${num(r.destinos)} ${E.real ? (r.destinos === 1 ? "país" : "países") : (r.destinos === 1 ? "destino" : "destinos")}`;
    $("t-bajada").textContent = E.real ? "Analicé compras de medicamentos para ver dónde se va la plata: fletes, proveedores y stock. Con el simulador podés probar qué conviene cambiar." : "El mismo tablero, con los datos que cargaste.";
    $("cifras").innerHTML = [[plata(r.valor), "gastados en productos"], [num(r.productos), "productos de " + num(r.proveedores) + " proveedores"], [r.tarde == null ? "s/d" : pct(r.tarde, 1), "de las entregas llegó tarde"],
      [r.plazo_med == null ? "s/d" : num(r.plazo_med) + " días", "tarda un pedido típico"], [r.flete ? plata(r.flete) : "s/d", "de flete, " + pct(r.flete_valor, 1) + " del valor"], [r.usd_kg == null ? "s/d" : plata(r.usd_kg), "de flete por kilo"]]
      .map(([a, b]) => `<div class="cifra"><b>${a}</b><span>${b}</span></div>`).join("");
  }

  const V = {
    panorama() {
      const d = C.resumen(directas()), b = brecha(), s = previo.env.length || previo.pre.ahorro ? C.simular(F, { ...K, ...Object.fromEntries(Object.entries(PERILLAS).map(([k, p]) => [k, p.def])) }, previo) : null, H = [];
      if (d.exacto != null) H.push(d.exacto > 0.5 ? ["entregas", pct(d.exacto), `de las compras directas figura entregado justo el día prometido. ${d.plazo_n ? `Pero el plazo real va de ${num(d.plazo_p10)} a ${num(d.plazo_p90)} días.` : ""}`, "Ver por qué engaña"]
        : ["entregas", pct(d.tarde), `de las compras directas llegó tarde, con ${num(d.atraso)} días de atraso en promedio.`, "Ver las entregas"]);
      if (b) H.push(["fletes", num(b.veces) + " veces", `más cuesta el kilo en un envío chico que en uno grande. En ${b.modo.toLowerCase()}, pasa de ${plata(b.chico[1])} a ${plata(b.grande[1])}.`, "Ver los fletes"]);
      if (s && s.total > 0) H.push(["simulador", plata(s.total), `se podrían haber ahorrado en ${num(anios())} ${Math.round(anios()) === 1 ? "año" : "años"} juntando envíos, usando más el barco y comprando mejor. Es una estimación.`, "Abrir el simulador"]);
      $("hallazgos").innerHTML = H.map((h) => `<button class="hallazgo c4" data-ir="${h[0]}"><strong>${h[1]}</strong><span>${h[2]}</span><em>${h[3]} →</em></button>`).join("");
      const a = Array.from(C.agrupar(F, (f) => C.anioDe(f.fe))).sort((x, y) => x[0] - y[0]).map(([k, l]) => [k, C.suma(l, (f) => f.v), l.length]);
      grafico("g-gasto", { grid: marco(), xAxis: ejeX(a.map((x) => x[0])), yAxis: ejeY((v) => num(v / 1e6, v && a.every((x) => x[1] < 5e6) ? 1 : 0)), tooltip: flota({ trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p) => `${p[0].name}<br><b>${plata(p[0].value)}</b><br>${num(a[p[0].dataIndex][2])} entregas` }),
        series: [barra(AZUL, { data: a.map((x) => x[1]) })] });
      tabla("d-gasto", ["Año", "Gasto", "Entregas"], a.map((x) => [x[0], plata(x[1]), num(x[2])]));
      const t = Array.from(C.agrupar(F, (f) => f.dst), ([k, l]) => [k, C.suma(l, (f) => f.v)]).sort((x, y) => y[1] - x[1]).slice(0, 8).reverse();
      grafico("g-destinos", { grid: marco({ right: 62, top: 4 }), xAxis: { type: "value", show: false }, yAxis: { ...ejeX(t.map((x) => corto(x[0], 20))), axisLine: { show: false } }, tooltip: flota({ trigger: "item", formatter: (p) => `${esc(t[p.dataIndex][0])}<br><b>${plata(p.value)}</b>` }),
        series: [barra(AZUL, { data: t.map((x) => x[1]), barMaxWidth: 20, itemStyle: { color: AZUL, borderRadius: [0, 4, 4, 0] }, cursor: "pointer", label: { show: true, position: "right", color: TINTA, formatter: (p) => plata(p.value).replace(E.moneda + " ", "") } })] }, (p) => filtrar("dst", t[p.dataIndex][0]));
    },

    entregas() {
      const d = C.resumen(directas()), r = C.resumen(F), hay = r.exacto != null;
      const engana = hay && d.exacto > 0.5;
      $("h-entregas").textContent = !hay ? "Falta la fecha prometida para medir la puntualidad" : engana ? `El ${pct(d.exacto)} de las compras directas figura justo a tiempo. Es demasiado bueno` : `El ${pct(r.tarde)} de las entregas llegó tarde`;
      $("p-entregas").textContent = !hay ? "Con esa columna, acá se ve quién cumple y quién no." : engana ? `Entre el pedido y la entrega pasan de ${num(d.plazo_p10)} a ${num(d.plazo_p90)} días. Con plazos tan variables es raro acertar el día exacto tantas veces. Mi hipótesis es que la fecha prometida se corrige sobre la marcha.` : `Las que se atrasan tardan ${num(r.atraso)} días más de lo prometido, en promedio.`;
      $("q-entregas").textContent = engana ? "Guardaría la primera fecha prometida y mediría contra esa. Mientras tanto, seguiría el plazo real de cada proveedor, que es lo que obliga a tener más o menos stock." : "Separaría los atrasos por proveedor y por transporte, y empezaría por los que más mueven el plazo promedio.";
      const cortes = [[-Infinity, -30, "30 o más antes"], [-29, -8, "8 a 29 antes"], [-7, -1, "1 a 7 antes"], [0, 0, "Justo ese día"], [1, 7, "1 a 7 tarde"], [8, 30, "8 a 30 tarde"], [31, Infinity, "Más de 30 tarde"]];
      const tipos = Array.from(C.agrupar(F.filter((f) => f.fc != null), (f) => f.tipo)).sort((a, b) => a[0] < b[0] ? -1 : 1).map(([k, l], i) => ({ name: k, n: l.length, color: k === "Compra directa" ? AZUL : NARANJA, data: cortes.map(([a, b]) => l.filter((f) => f.fe - f.fc >= a && f.fe - f.fc <= b).length / l.length) }));
      grafico("g-desvio", !tipos.length ? { vacio: "Falta la fecha prometida." } : { legend: leyenda, grid: marco({ top: 40 }), xAxis: ejeX(cortes.map((c) => c[2]), { interval: 0, fontSize: 12, ...(innerWidth < 560 ? { rotate: 40 } : { width: 62, overflow: "break" }) }), yAxis: ejeY((v) => pct(v)),
        tooltip: flota({ trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p) => p[0].name + "<br>" + rotulo(p, (v) => pct(v, 1)) }), series: tipos.map((t) => barra(t.color, { name: t.name, data: t.data, barGap: "8%" })) });
      if (tipos.length) tabla("d-desvio", ["Días"].concat(tipos.map((t) => esc(t.name))), cortes.map((c, i) => [c[2]].concat(tipos.map((t) => pct(t.data[i], 1)))));
      const pl = F.filter((f) => f.fp != null).map((f) => f.fe - f.fp), tr = [];
      for (let a = 0; a < 300; a += 30) tr.push([a ? a + " a " + (a + 29) : "0 a 29", pl.filter((x) => x >= a && x < a + 30).length]);
      tr.push(["300 o más", pl.filter((x) => x >= 300).length]);
      grafico("g-plazo", !pl.length ? { vacio: "Falta la fecha de pedido." } : { grid: marco(), xAxis: ejeX(tr.map((x) => x[0]), { rotate: 35, fontSize: 12 }), yAxis: ejeY((v) => num(v)), tooltip: flota({ trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p) => `${p[0].name} días<br><b>${num(p[0].value)} entregas</b> (${pct(p[0].value / pl.length)})` }), series: [barra(AZUL, { data: tr.map((x) => x[1]), barMaxWidth: 40 })] });
      tabla("d-plazo", ["Días", "Entregas", "Parte"], tr.map((x) => [x[0], num(x[1]), pct(x[1] / Math.max(1, pl.length))]));
      const y = Array.from(new Set(F.map((f) => C.anioDe(f.fe)))).sort(), ser = tipos.map((t) => ({ ...t, data: y.map((a) => { const l = F.filter((f) => f.tipo === t.name && f.fc != null && C.anioDe(f.fe) === a); return l.length < 10 ? null : l.filter((f) => f.fe === f.fc).length / l.length; }) }));
      grafico("g-exacto", !tipos.length ? { vacio: "Falta la fecha prometida." } : { legend: leyenda, grid: marco({ top: 40 }), xAxis: { ...ejeX(y), boundaryGap: y.length < 3 }, yAxis: ejeY((v) => pct(v), { min: 0, max: 1 }), tooltip: flota({ trigger: "axis", formatter: (p) => p[0].name + "<br>" + rotulo(p, (v) => v == null ? "pocos datos" : pct(v)) }),
        series: ser.map((t) => ({ type: "line", name: t.name, data: t.data, symbol: "circle", symbolSize: 8, lineStyle: { width: 2, color: t.color }, itemStyle: { color: t.color, borderColor: "#fff", borderWidth: 2 } })) });
    },

    fletes() {
      const b = brecha(), cur = curvaEspera(), op = optimo(cur), hay = previo.env.length > 0;
      $("h-fletes").textContent = b ? `El kilo cuesta ${num(b.veces)} veces más en un envío chico que en uno grande` : hay ? "Hay pocos envíos con peso para comparar tarifas" : "Faltan el peso y el costo de flete";
      $("p-fletes").textContent = b ? `En ${b.modo.toLowerCase()}, un envío de ${num(b.chico[0])} kg paga ${plata(b.chico[1])} por kilo. Uno de ${num(b.grande[0] / 1000)} toneladas paga ${plata(b.grande[1])}.` : "Con esas dos columnas se arma solo el tarifario y se calcula cuánto conviene esperar.";
      $("q-fletes").textContent = b && op[1] > 0 ? `Juntaría lo que un proveedor manda al mismo destino dentro de unos ${op[0]} días. Son ${plata(op[1])} menos en flete, ya restado el costo de esperar. Los urgentes salen igual.` : "Cargaría peso y flete en cada envío: sin eso no se puede negociar una tarifa.";
      const M = ["Avión", "Camión", "Barco"].filter((m) => previo.tar[m]).concat(Object.keys(previo.tar).filter((m) => !(m in COLOR_MODO) && m !== "Sin dato").slice(0, 1));
      grafico("g-tarifa", !M.length ? { vacio: "Hacen falta al menos 16 envíos con peso y flete por transporte." } : { legend: leyenda, grid: marco({ top: 40, bottom: 26 }), xAxis: { type: "log", name: "Peso del envío (kg)", nameLocation: "middle", nameGap: 28, min: 10, max: 50000, splitLine: { show: false }, axisLine: { lineStyle: { color: "#c2cbd7" } }, axisLabel: { color: TINTA2, fontSize: 13, formatter: (v) => [10, 100, 1000, 10000, 100000].includes(v) ? num(v) : "" } },
        yAxis: { type: "log", min: (v) => Math.min(1, v.min * 0.9), splitLine: { lineStyle: { color: LINEA } }, axisLabel: { color: TINTA2, fontSize: 13, formatter: (v) => [0.1, 1, 10, 100, 1000, 10000].some((x) => Math.abs(v / x - 1) < 0.01) ? E.moneda + " " + num(v, v < 1 ? 1 : 0) : "" } }, tooltip: flota({ trigger: "item", formatter: (p) => `${esc(p.seriesName)}, ${num(p.value[0])} kg<br><b>${plata(p.value[1])} por kilo</b><br>${num(p.value[2])} envíos` }),
        series: M.map((m) => ({ type: "line", name: m, data: previo.tar[m].puntos, symbol: "circle", symbolSize: 9, lineStyle: { width: 2, color: COLOR_MODO[m] || AMARILLO }, itemStyle: { color: COLOR_MODO[m] || AMARILLO, borderColor: "#fff", borderWidth: 2 } })) });
      if (M.length) tabla("d-tarifa", ["Transporte", "Peso típico (kg)", "Por kilo", "Envíos"], M.flatMap((m) => previo.tar[m].puntos.map((p) => [esc(m), num(p[0]), plata(p[1]), num(p[2])])));
      grafico("g-espera", hay && b ? espera(cur, op, null) : { vacio: "Faltan envíos con peso y flete." });
      const y = Array.from(new Set(previo.env.map((e) => C.anioDe(e.fe)))).sort(), orden = ["Avión", "Camión", "Barco", "Avión chárter"].filter((m) => previo.env.some((e) => e.modo === m)), resto = previo.env.some((e) => !(e.modo in COLOR_MODO));
      const s = orden.map((m) => ({ name: m, color: COLOR_MODO[m], data: y.map((a) => C.suma(previo.env.filter((e) => e.modo === m && C.anioDe(e.fe) === a), (e) => e.fl)) }));
      if (resto) s.push({ name: "Otro o sin dato", color: GRIS, data: y.map((a) => C.suma(previo.env.filter((e) => !(e.modo in COLOR_MODO) && C.anioDe(e.fe) === a), (e) => e.fl)) });
      grafico("g-modos", !s.length ? { vacio: "Faltan envíos con flete." } : { legend: leyenda, grid: marco({ top: innerWidth < 560 ? 66 : 40 }), xAxis: ejeX(y), yAxis: ejeY((v) => num(v / 1e6, y.length && previo.pre && C.suma(previo.env, (e) => e.fl) > 2e7 ? 0 : 1)), tooltip: flota({ trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p) => p[0].name + "<br>" + rotulo(p.filter((x) => x.value), plata) }),
        series: s.map((x) => ({ type: "bar", stack: "f", name: x.name, data: x.data, barMaxWidth: 34, itemStyle: { color: x.color, borderColor: "#fff", borderWidth: 1 } })) });
      if (s.length) tabla("d-modos", ["Año"].concat(s.map((x) => x.name)), y.map((a, i) => [a].concat(s.map((x) => plata(x.data[i])))));
    },

    proveedores() {
      const T = C.tanteador(F, Object.values(PESOS)), P = previo.pre;
      $("h-proveedores").textContent = T.length > 1 ? `${T[0].prov} queda primero y ${T[T.length - 1].prov}, último` : "Hacen falta al menos dos proveedores con 20 entregas";
      if (!T.length) $("t-proveedores").innerHTML = "<p>Con estos filtros no hay proveedores con suficientes entregas.</p>";
      else tabla("t-proveedores", ["Proveedor", "Nota", "En fecha", "Plazo", "Variación del plazo", "Precio contra el mejor", "Gasto"], T.map((x) => [esc(x.prov), `<span class="nota"><i style="width:${Math.max(2, Math.round(x.nota * 0.7))}px"></i>${num(x.nota)}</span>`, pct(x.atiempo), num(x.plazo) + " días", pct(x.variab), x.precio == null ? "sin comparar" : x.precio < 1.0005 ? "el mejor" : "+" + pct(x.precio - 1, 1), plata(x.valor)]));
      $("h-precios").textContent = P.casos.length ? `Comprar siempre al más barato habría ahorrado ${plata(P.ahorro)}` : "No hay productos comprados a dos proveedores en el mismo trimestre";
      if (P.casos.length) tabla("t-precios", ["Producto", "Trimestre", "El más barato", "El más caro", "Diferencia total"], P.casos.slice(0, 10).map((c) => {
        const o = c.precios.slice().sort((a, b) => a.precio - b.precio), z = o[o.length - 1];
        return [esc(corto(c.prod, 70)), `${c.tri}° de ${c.anio}`, `${esc(o[0].prov)} ${plata(o[0].precio)}`, `${esc(z.prov)} ${plata(z.precio)}`, plata(c.ahorro)];
      }), [2, 3]); else $("t-precios").innerHTML = "";
    },

    stock() {
      const S = C.stock(F, { servicio: K.servicio, tasa: K.tasa, orden: K.orden, dem: K.dem, plazo: K.plazo, variab: K.variab }), total = C.suma(S, (x) => x.ss * x.c), dem = C.suma(S, (x) => x.solo_dem), parte = total ? 1 - dem / total : 0;
      $("h-stock").textContent = S.length ? `${pct(parte)} del stock de seguridad existe solo porque los plazos varían` : "Hacen falta fechas de pedido y más movimiento para calcular el stock";
      $("p-stock").textContent = S.length ? `Cubrirse pide ${plata(total)}. Si cada proveedor tardara siempre lo mismo, alcanzaría con ${plata(dem)}.` : "Se necesitan al menos 6 fechas de entrega por producto.";
      const t = S.slice(0, 10).reverse();
      grafico("g-stock", !S.length ? { vacio: "No hay productos con suficiente movimiento." } : { legend: leyenda, grid: marco({ top: 36, right: 24 }), xAxis: ejeY((v) => num(v / 1e6, total < 5e6 ? 1 : 0)), yAxis: { ...ejeX(t.map((x) => corto(x.prod, innerWidth < 560 ? 18 : 34)), { fontSize: 12 }), axisLine: { show: false } },
        tooltip: flota({ trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p) => esc(t[p[0].dataIndex].prod) + "<br>" + rotulo(p, plata) }),
        series: [{ name: "Por la demanda", color: AZUL, data: t.map((x) => x.solo_dem) }, { name: "Por los plazos", color: NARANJA, data: t.map((x) => x.ss * x.c - x.solo_dem) }].map((s) => ({ type: "bar", stack: "s", name: s.name, data: s.data, barMaxWidth: 20, itemStyle: { color: s.color, borderColor: "#fff", borderWidth: 1 } })) });
      const g = C.suma(S, (x) => x.gasto);
      let ac = 0;
      tabla("t-stock", ["Producto", "Clase", "Demanda por mes", "Plazo", "Stock de seguridad", "Pedir al llegar a", "Lote", "Plata parada"], S.slice(0, 25).map((x) => {
        const cl = ac < 0.8 * g ? "A" : ac < 0.95 * g ? "B" : "C";
        ac += x.gasto;
        return [esc(corto(x.prod, 70)), `<span class="clase ${cl}">${cl}</span>`, num(x.d * 30.4375), num(x.L) + " días", num(x.ss), num(x.rop), num(x.eoq), plata(x.capital)];
      }));
    },

    simulador() {
      const s = C.simular(F, K, previo), a = anios(), cur = curvaEspera(), op = optimo(cur), dif = s.stockDespues - s.stockAntes;
      $("r-mini").textContent = plata(s.total);
      $("r-total").innerHTML = `<strong>${plata(s.total)}</strong><p>${s.total >= 0 ? "de ahorro" : "de pérdida"} en ${num(a)} ${Math.round(a) === 1 ? "año" : "años"}, unos <b>${plata(s.total / a)} por año</b>. ` +
        (s.flete ? `Los fletes bajan <b>${pct((s.juntar + s.enBarco) / s.flete, 1)}</b>${K.tarifas ? `, pero la suba de tarifas ${K.tarifas > 0 ? "cuesta" : "ahorra"} ${plata(Math.abs(s.alzaFlete))}` : ""} y quedan <b>${num(100 * (1 - s.con.n / Math.max(1, previo.env.length)))} % menos</b> de envíos. ` : "") +
        (s.stockAntes ? (Math.abs(dif) < 1 ? "El stock necesario no cambia." : `El stock necesario ${dif > 0 ? "sube" : "baja"} <b>${plata(Math.abs(dif))}</b>.`) : "") + "</p>";
      const h = [["Juntar envíos", s.juntar], ["Más barco", s.enBarco], ["Mejor precio", s.precio]].reverse();
      grafico("g-ahorro", { grid: marco({ right: 66, top: 8 }), xAxis: { type: "value", show: false }, yAxis: { ...ejeX(h.map((x) => x[0])), axisLine: { show: false } }, tooltip: flota({ trigger: "item", formatter: (p) => `${p.name}<br><b>${plata(p.value)}</b>` }), series: [barra(AZUL, { data: h.map((x) => ({ value: x[1], itemStyle: { color: x[1] < 0 ? "#dc3c3d" : AZUL, borderRadius: [0, 4, 4, 0] } })), barMaxWidth: 28, label: { show: true, position: "right", color: TINTA, formatter: (p) => plata(p.value).replace(E.moneda + " ", "") } })] });
      grafico("g-capital", !s.stockAntes ? { vacio: "Faltan fechas de pedido para calcular el stock." } : { grid: marco({ top: 26 }), xAxis: ejeX(["Hoy", "Con tus cambios"]), yAxis: ejeY((v) => num(v / 1e6, s.stockAntes < 5e6 ? 1 : 0)), tooltip: flota({ trigger: "item", formatter: (p) => `${p.name}<br><b>${plata(p.value)}</b>` }), series: [barra(AZUL, { data: [{ value: s.stockAntes, itemStyle: { color: GRIS } }, s.stockDespues], barMaxWidth: 64, label: { show: true, position: "top", color: TINTA, formatter: (p) => plata(p.value).replace(E.moneda + " ", "") } })] });
      const bien = cur.filter((c) => c[1] >= 0.95 * op[1]).map((c) => c[0]);
      $("p-curva").textContent = s.flete && op[1] > 0 ? `Entre ${bien[0]} y ${bien[bien.length - 1]} días se ahorra casi lo mismo. Más allá, tener la mercadería parada cuesta más. La línea gris es tu elección.` : "Con estos datos no conviene esperar.";
      grafico("g-curva", s.flete ? espera(cur, op, K.dias) : { vacio: "Faltan peso y costo de flete." });
      document.querySelectorAll("#casos button").forEach((b, i) => b.setAttribute("aria-pressed", String(Object.keys(PERILLAS).every((k) => K[k] === (k in CASOS[i][1] ? CASOS[i][1][k] : PERILLAS[k].def)))));
    },
    empresa() {},
    metodo() {},
  };

  function espera(cur, op, dia) {
    const marca = [{ coord: op, symbol: "circle", symbolSize: 12, itemStyle: { color: NARANJA, borderColor: "#fff", borderWidth: 2 }, label: { show: true, position: "top", color: TINTA, fontWeight: 600, formatter: `Mejor: ${op[0]} días, ${plata(op[1])}` } }];
    return { grid: marco({ top: 34, bottom: 24, right: 20 }), xAxis: { type: "value", min: 0, max: 90, interval: 15, name: "Días de espera", nameLocation: "middle", nameGap: 26, splitLine: { show: false }, axisLine: { lineStyle: { color: "#c2cbd7" } }, axisLabel: { color: TINTA2, fontSize: 13 } },
      yAxis: ejeY((v) => v ? num(v / 1e6, 1).replace("-", "−") + " M" : "0"), tooltip: flota({ trigger: "axis", formatter: (p) => `Esperando ${p[0].value[0]} días<br><b>${plata(p[0].value[1])}</b>` }),
      series: [{ type: "line", data: cur, showSymbol: false, lineStyle: { width: 2.5, color: AZUL }, itemStyle: { color: AZUL }, markPoint: { data: op[1] > 0 ? marca : [] },
        markLine: { silent: true, symbol: "none", label: { show: true, color: TINTA2, formatter: (p) => p.name }, data: [{ yAxis: 0, name: "", lineStyle: { color: "#8b97a8", type: "solid", width: 1 }, label: { show: false } }].concat(dia == null ? [] : [{ xAxis: dia, name: "tu elección", lineStyle: { color: TINTA2, type: "solid", width: 1.5 }, label: { show: false } }]) } }] };
  }

  /* ---------- armado y navegación ---------- */
  function dibujar() { pintarPerillas(); V[vista](); }
  function aplicar() {
    F = E.filas.filter((f) => (!filtro.anio || C.anioDe(f.fe) === +filtro.anio) && (!filtro.dst || f.dst === filtro.dst) && (!filtro.prov || f.prov === filtro.prov) && (!filtro.modo || f.modo === filtro.modo));
    if (!F.length) { Object.keys(filtro).forEach((k) => { filtro[k] = ""; }); F = E.filas; opciones(); $("f-limpiar").textContent = "Esa combinación no tenía entregas"; $("f-limpiar").hidden = false; setTimeout(() => { $("f-limpiar").textContent = "Quitar filtros"; $("f-limpiar").hidden = true; }, 2600); }
    else $("f-limpiar").hidden = !Object.values(filtro).some(Boolean);
    previo = C.preparar(F);
    cabecera(); mapa(); dibujar();
  }
  function opciones() {
    const poner = (id, k, lista, todos) => { $(id).innerHTML = `<option value="">${todos}</option>` + lista.map((x) => `<option value="${esc(x)}">${esc(x)}</option>`).join(""); $(id).value = filtro[k]; };
    const lista = (f) => Array.from(new Set(E.filas.map(f))).sort((a, b) => String(a).localeCompare(String(b), "es"));
    poner("f-anio", "anio", lista((f) => C.anioDe(f.fe)), "Todos"); poner("f-dst", "dst", lista((f) => f.dst), "Todos"); poner("f-prov", "prov", lista((f) => f.prov), "Todos"); poner("f-modo", "modo", lista((f) => f.modo), "Todos");
  }
  function filtrar(k, v) { filtro[k] = String(v); $("f-" + k).value = String(v); aplicar(); }
  for (const k of Object.keys(filtro)) $("f-" + k).addEventListener("change", (e) => filtrar(k, e.target.value));
  $("f-limpiar").addEventListener("click", () => { Object.keys(filtro).forEach((k) => { filtro[k] = ""; }); opciones(); aplicar(); });

  function ir(v, mover) {
    if (!V[v]) v = "panorama";
    vista = v;
    document.querySelectorAll(".vista").forEach((s) => { s.hidden = s.id !== "v-" + v; });
    document.querySelectorAll("#solapas button").forEach((b) => { const si = b.dataset.v === v; b.setAttribute("aria-selected", si); b.tabIndex = si ? 0 : -1; if (si) { const c = b.parentNode; c.scrollLeft = b.offsetLeft - c.offsetLeft - 60; } });
    $("filtros").hidden = v === "empresa" || v === "metodo";
    $("filtros").style.display = $("filtros").hidden ? "none" : "";
    if (location.hash !== "#" + v) history.replaceState(null, "", "#" + v);
    dibujar();
    G.forEach((g) => { if (g.getDom().offsetWidth) g.resize(); });
    if (mover) { const y = document.querySelector(".barra").offsetTop; if (Math.abs(scrollY - y) > 4) scrollTo({ top: y, behavior: quieto ? "auto" : "smooth" }); }
  }
  $("solapas").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) ir(b.dataset.v, true); });
  $("solapas").addEventListener("keydown", (e) => {
    const l = Array.from(e.currentTarget.children), i = l.findIndex((b) => b.dataset.v === vista), j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: l.length - 1 }[e.key];
    if (j != null) { e.preventDefault(); const b = l[(j + l.length) % l.length]; ir(b.dataset.v, true); b.focus({ preventScroll: true }); }
  });
  $("hallazgos").addEventListener("click", (e) => { const b = e.target.closest("[data-ir]"); if (b) ir(b.dataset.ir, true); });
  $("ir-empresa").addEventListener("click", () => ir("empresa", true));
  $("ir-simulador").addEventListener("click", () => ir("simulador", true));
  addEventListener("hashchange", () => ir(location.hash.slice(1)));

  /* perillas de cada vista */
  const caja = (id, lista) => { const d = $(id); lista.forEach((x) => { if (x in PERILLAS) d.append(perilla(x, d)); else { const h = document.createElement("div"); h.className = "grupo"; h.textContent = x; d.append(h); } }); };
  caja("k-sim", ["Lo que podés decidir", "dias", "barco", "precio", "servicio", "Lo que puede pasar", "tarifas", "dem", "plazo", "variab", "Supuestos", "logro", "tasa", "extra", "orden"]);
  $("k-sim").insertAdjacentHTML("beforeend", '<div class="mini"><span>Ahorro total</span><b id="r-mini"></b></div>');
  caja("k-stock", ["servicio", "variab", "plazo", "dem", "tasa", "orden"]);
  $("casos").innerHTML = CASOS.map((c) => `<button type="button">${c[0]}</button>`).join("");
  $("casos").addEventListener("click", (e) => { const i = Array.from($("casos").children).indexOf(e.target); if (i >= 0) { reiniciar(); Object.assign(K, CASOS[i][1]); pedir(); } });
  const NOMBRES = { atiempo: "Entregar en fecha", plazo: "Tardar poco", variab: "Tardar siempre lo mismo", precio: "Buen precio" };
  for (const k in PESOS) {
    const d = document.createElement("div"); d.className = "perilla";
    d.innerHTML = `<label for="w-${k}">${NOMBRES[k]}</label><output>${PESOS[k]}</output><input type="range" id="w-${k}" min="0" max="100" step="5" value="${PESOS[k]}">`;
    d.querySelector("input").addEventListener("input", (e) => { PESOS[k] = +e.target.value; d.querySelector("output").textContent = PESOS[k]; pedir(); });
    $("k-pesos").append(d);
  }

  /* cargar otra empresa */
  function usar(x) { E = x; Object.keys(filtro).forEach((k) => { filtro[k] = ""; }); reiniciar(); opciones(); $("volver").hidden = !!E.real; aplicar(); }
  async function cargar(archivo) {
    const caja = $("informe");
    if (!archivo) return;
    caja.innerHTML = '<div class="aviso">Leyendo…</div>';
    try {
      const r = await window.Lector.leerArchivo(archivo), nombre = $("e-nombre").value.trim() || archivo.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
      usar({ filas: r.filas, nombre, moneda: $("e-moneda").value });
      const falta = [["flete", "el costo de flete"], ["peso_kg", "el peso"], ["fecha_pedido", "la fecha de pedido"], ["fecha_prometida", "la fecha prometida"]].filter(([k]) => r.faltan.includes(k)).map((x) => x[1]);
      caja.innerHTML = `<div class="aviso"><b>Listo: se usaron ${num(r.filas.length)} de ${num(r.leidas)} filas.</b> Todo el tablero ya muestra a ${esc(nombre)}.` +
        (r.avisos.length || falta.length ? "<ul>" + r.avisos.map((a) => `<li>${num(a.n)} ${esc(a.texto)}. Por ejemplo, fila ${a.ejemplos.join(", ")}.</li>`).join("") + (falta.length ? `<li>Falta ${falta.join(", ")}, así que algunas cuentas no aparecen.</li>` : "") + "</ul>" : "") +
        '<p style="margin-top:12px"><button class="boton" data-ir="panorama">Ver el tablero</button></p></div>';
    } catch (e) { caja.innerHTML = `<div class="aviso mal"><b>No se pudo cargar.</b> ${esc(e.message)}</div>`; }
  }
  $("informe").addEventListener("click", (e) => { if (e.target.dataset.ir) { scrollTo({ top: 0 }); ir("panorama"); } });
  $("archivo").addEventListener("change", (e) => { cargar(e.target.files[0]); e.target.value = ""; });
  const s = $("soltar");
  ["dragover", "dragenter"].forEach((t) => s.addEventListener(t, (e) => { e.preventDefault(); s.classList.add("encima"); }));
  ["dragleave", "drop"].forEach((t) => s.addEventListener(t, (e) => { e.preventDefault(); s.classList.remove("encima"); }));
  s.addEventListener("drop", (e) => cargar(e.dataTransfer.files[0]));
  $("volver").addEventListener("click", () => { $("informe").innerHTML = ""; usar(REAL); });
  $("e-nombre").addEventListener("input", (e) => { if (!E.real && e.target.value.trim()) { E.nombre = e.target.value.trim(); $("caso").textContent = E.nombre; } });
  $("e-moneda").addEventListener("change", (e) => { if (!E.real) { E.moneda = e.target.value; aplicar(); } });

  const q = window.DATOS.calidad;
  tabla("t-calidad", ["Problema", "Filas", "Qué se hizo"], [
    ["El flete dice “ver envío tal”", num(q.flete_en_otra_fila), "Se buscó el importe y se repartió"], ["Sin fecha de pedido", num(q.sin_fecha_de_pedido), "No entran en los plazos"],
    ["El flete ya está en el precio", num(q.flete_incluido_en_precio), "No entran en los fletes"], ["Flete facturado aparte", num(q.flete_facturado_aparte), "No entran en los fletes"],
    ["Sin peso", num(q.peso_sin_cargar), "No entran en el costo por kilo"], ["Entregadas antes de pedirse", num(q.fechas_invertidas), "Se ignoró la fecha de pedido"],
    ["Nombres de proveedor", num(q.proveedores_original), "Resultaron ser " + num(q.proveedores_unificados) + ": se unificaron"]].map((f) => f), [2]);

  opciones();
  vista = location.hash.slice(1) in V ? location.hash.slice(1) : "panorama";
  aplicar();
  ir(vista);
  window.Torre = { estado: () => ({ E, F, K, vista, previo }), cargar, usar, filtrar, REAL };
})();
