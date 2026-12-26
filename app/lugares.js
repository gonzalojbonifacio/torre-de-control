/* Ubicación aproximada de países, provincias argentinas y ciudades, para dibujar el mapa.
   [latitud, longitud, código del país en el mapa]. Sirve para los datos reales y para los de cualquier empresa. */
(function (raiz) {
  "use strict";
  const L = {
    "Afganistán": [34, 66, "004"], "Angola": [-12.3, 17.5, "024"], "Belice": [17.2, -88.6, "084"], "Benín": [9.6, 2.3, "204"], "Botsuana": [-22.2, 23.8, "072"],
    "Burkina Faso": [12.3, -1.7, "854"], "Burundi": [-3.4, 29.9, "108"], "Camerún": [5.7, 12.7, "120"], "R. D. del Congo": [-3, 23.6, "180"], "Costa de Marfil": [7.6, -5.6, "384"],
    "Rep. Dominicana": [18.9, -70.5, "214"], "Etiopía": [8.6, 39.6, "231"], "Ghana": [7.9, -1.2, "288"], "Guatemala": [15.7, -90.4, "320"], "Guinea": [10.4, -10.9, "324"],
    "Guyana": [4.8, -58.9, "328"], "Haití": [18.9, -72.7, "332"], "Kazajistán": [48, 67, "398"], "Kenia": [0.6, 37.8, "404"], "Kirguistán": [41.5, 74.5, "417"], "Líbano": [33.9, 35.9, "422"],
    "Lesoto": [-29.6, 28.2, "426"], "Liberia": [6.5, -9.3, "430"], "Libia": [27, 18, "434"], "Malaui": [-13.2, 34.3, "454"], "Malí": [17.3, -3.5, "466"], "Mozambique": [-17.3, 35.5, "508"],
    "Namibia": [-22.1, 17.2, "516"], "Nigeria": [9.6, 8.1, "566"], "Pakistán": [29.9, 69.3, "586"], "Ruanda": [-2, 29.9, "646"], "Senegal": [14.4, -14.5, "686"], "Sierra Leona": [8.6, -11.8, "694"],
    "Sudáfrica": [-29, 25.1, "710"], "Sudán del Sur": [7.3, 30.2, "728"], "Sudán": [16, 30, "729"], "Esuatini": [-26.6, 31.5, "748"], "Tanzania": [-6.3, 34.8, "834"], "Togo": [8.5, 1, "768"],
    "Uganda": [1.3, 32.4, "800"], "Vietnam": [16.6, 106.3, "704"], "Zambia": [-13.5, 27.8, "894"], "Zimbabue": [-19, 29.9, "716"],
    "Argentina": [-35.4, -65.2, "032"], "Brasil": [-10.8, -53.1, "076"], "Chile": [-33.5, -70.7, "152"], "Uruguay": [-32.8, -56, "858"], "Paraguay": [-23.2, -58.4, "600"], "Bolivia": [-16.7, -64.7, "068"],
    "Perú": [-9.2, -74.4, "604"], "Ecuador": [-1.4, -78.8, "218"], "Colombia": [3.9, -73.1, "170"], "Venezuela": [7.1, -66.2, "862"], "México": [23.9, -102.5, "484"], "Estados Unidos": [39.8, -98.6, "840"],
    "Canadá": [56, -106, "124"], "España": [40.2, -3.6, "724"], "Portugal": [39.6, -8.5, "620"], "Francia": [46.6, 2.5, "250"], "Italia": [42.8, 12.1, "380"], "Alemania": [51.1, 10.4, "276"],
    "Reino Unido": [54, -2.9, "826"], "Países Bajos": [52.2, 5.6, "528"], "Bélgica": [50.6, 4.7, "056"], "Suiza": [46.8, 8.2, "756"], "Polonia": [52.1, 19.4, "616"], "Turquía": [39.1, 35.2, "792"],
    "Marruecos": [31.9, -6.3, "504"], "Egipto": [26.5, 29.9, "818"], "China": [35, 103, "156"], "India": [22.9, 79.6, "356"], "Japón": [37.6, 138, "392"], "Corea del Sur": [36.4, 127.8, "410"],
    "Tailandia": [15.1, 101, "764"], "Indonesia": [-2.2, 117.3, "360"], "Malasia": [3.8, 109.7, "458"], "Bangladesh": [23.9, 90.2, "050"], "Camboya": [12.7, 104.9, "116"], "Australia": [-25.7, 134.5, "036"],
    "Buenos Aires": [-36.7, -60.5], "CABA": [-34.6, -58.4], "Catamarca": [-27.3, -66.9], "Chaco": [-26.4, -60.8], "Chubut": [-43.8, -68.5], "Córdoba": [-32.1, -63.8], "Corrientes": [-28.8, -57.8],
    "Entre Ríos": [-32.1, -59.2], "Formosa": [-24.9, -59.9], "Jujuy": [-23.3, -65.8], "La Pampa": [-37.1, -65.4], "La Rioja": [-29.7, -67.2], "Mendoza": [-34.6, -68.6], "Misiones": [-26.9, -54.7],
    "Neuquén": [-38.6, -70.1], "Río Negro": [-40.4, -67.2], "Salta": [-24.3, -64.8], "San Juan": [-30.9, -68.9], "San Luis": [-33.8, -66], "Santa Cruz": [-48.8, -70], "Santa Fe": [-30.7, -61],
    "Santiago del Estero": [-27.8, -63.3], "Tierra del Fuego": [-54.4, -67.4], "Tucumán": [-26.9, -65.4], "Rosario": [-32.9, -60.7], "Bahía Blanca": [-38.7, -62.3], "Mar del Plata": [-38, -57.6],
    "San Pablo": [-23.6, -46.6], "Santiago de Chile": [-33.5, -70.7], "Montevideo": [-34.9, -56.2], "Asunción": [-25.3, -57.6], "Lima": [-12, -77], "Bogotá": [4.7, -74.1], "Ciudad de México": [19.4, -99.1],
    "Campana": [-34.2, -58.9], "Zárate": [-34.1, -59], "Pilar": [-34.5, -58.9], "La Plata": [-34.9, -57.9], "Ezeiza": [-34.8, -58.5], "Dock Sud": [-34.6, -58.3], "Tandil": [-37.3, -59.1], "Comodoro Rivadavia": [-45.9, -67.5],
  };
  const OTROS = { "brazil": "Brasil", "mexico": "México", "eeuu": "Estados Unidos", "ee uu": "Estados Unidos", "usa": "Estados Unidos", "united states": "Estados Unidos", "germany": "Alemania", "france": "Francia",
    "spain": "España", "italy": "Italia", "south africa": "Sudáfrica", "netherlands": "Países Bajos", "holanda": "Países Bajos", "turkey": "Turquía", "morocco": "Marruecos", "japan": "Japón", "uk": "Reino Unido",
    "capital federal": "CABA", "ciudad de buenos aires": "CABA", "ciudad autonoma de buenos aires": "CABA", "amba": "CABA", "gba": "CABA", "provincia de buenos aires": "Buenos Aires", "pba": "Buenos Aires", "sao paulo": "San Pablo" };
  const plano = (t) => String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
  const indice = new Map(Object.keys(L).map((k) => [plano(k), L[k]]));
  for (const [k, v] of Object.entries(OTROS)) indice.set(k, L[v]);
  raiz.Lugares = { buscar: (t) => indice.get(plano(t)) || null };

  /* TopoJSON a GeoJSON, solo lo que usa este mapa. El id numérico queda como nombre. */
  raiz.Lugares.geojson = function (topo) {
    const { scale: s, translate: d } = topo.transform;
    const arcos = topo.arcs.map((a) => { let x = 0, y = 0; return a.map((p) => { x += p[0]; y += p[1]; return [x * s[0] + d[0], y * s[1] + d[1]]; }); });
    /* Rusia y Fiyi cruzan el borde del mapa: se corre el pedazo que queda del otro lado */
    const anillo = (l) => {
      const p = l.reduce((r, i) => { const a = i < 0 ? arcos[~i].slice().reverse() : arcos[i]; return r.concat(r.length ? a.slice(1) : a); }, []), x = p.map((c) => c[0]);
      return Math.max(...x) - Math.min(...x) > 300 ? p.map((c) => [c[0] < 0 ? c[0] + 360 : c[0], c[1]]) : p;
    };
    return { type: "FeatureCollection", features: topo.objects.countries.geometries.filter((g) => g.id !== "010").map((g, i) => ({
      type: "Feature", properties: { name: g.id || "x" + i },
      geometry: { type: g.type, coordinates: g.type === "Polygon" ? g.arcs.map(anillo) : g.arcs.map((p) => p.map(anillo)) } })) };
  };
})(typeof window !== "undefined" ? window : globalThis);
