// Monitor de precios de gasolina. Sin dependencias salvo Leaflet (CDN con SRI).
// Todo texto que viene de los datos se inserta con textContent, nunca con innerHTML.

const NOMBRE = { regular: "Magna", premium: "Premium", diesel: "Diésel" };
const MOTIVOS = {
  id_invalido: "ID de estación inválido",
  id_duplicado: "ID de estación repetido",
  producto_desconocido: "Combustible desconocido",
  precio_no_numerico: "Precio que no es número",
  duplicado_en_conflicto: "Mismo combustible con dos precios",
  fuera_de_rango: "Precio fuera de $15–$40",
  estacion_sin_ubicacion: "Estación sin ubicación válida",
  coordenadas_vacias: "Sin coordenadas o en 0",
  fuera_de_caja: "Coordenadas fuera de México",
  fuera_de_mexico: "A más de 2 km de cualquier municipio",
};
const peso = new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN" });
const entero = new Intl.NumberFormat("es-MX");
const decimal1 = new Intl.NumberFormat("es-MX", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const pct = (v) => `${decimal1.format(v)}%`;
const fechaLarga = (iso) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "long", year: "numeric" });
const $ = (id) => document.getElementById(id);

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") nodo.className = v;
    else if (k === "text") nodo.textContent = v;
    else if (k.startsWith("on")) nodo.addEventListener(k.slice(2), v);
    else nodo.setAttribute(k, v);
  }
  for (const h of hijos) if (h != null) nodo.append(h);
  return nodo;
}
const filas = (t) => t.filas.map((f) => Object.fromEntries(t.columnas.map((c, i) => [c, f[i]])));
const css = (nombre) => getComputedStyle(document.documentElement).getPropertyValue(nombre).trim();

function cuantil(ordenados, q) {
  // Igual que quantile_cont de DuckDB y la mediana de pandas: interpolación lineal.
  const pos = (ordenados.length - 1) * q;
  const base = Math.floor(pos);
  const siguiente = ordenados[base + 1];
  return siguiente === undefined ? ordenados[base] : ordenados[base] + (pos - base) * (siguiente - ordenados[base]);
}

function distanciaKm(a, b) {
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

async function cargar(nombre) {
  const r = await fetch(`datos/${nombre}.json`);
  if (!r.ok) throw new Error(`No se pudo cargar ${nombre}.json (${r.status})`);
  return r.json();
}

const [resumen, tablaEstaciones, nombres, porEstado, porMunicipio, porRazon, serie, prediccion] =
  await Promise.all(
    ["resumen", "estaciones", "municipios_nombres", "por_estado", "por_municipio", "por_razon_social", "serie", "prediccion"].map(cargar),
  );

const TOPES = resumen.topes;
const estaciones = filas(tablaEstaciones).map((e) => ({
  ...e,
  cve_ent: e.cvegeo.slice(0, 2),
  municipio: nombres[e.cvegeo][0],
  estado: nombres[e.cvegeo][1],
}));
const estados = filas(porEstado);
const municipios = filas(porMunicipio);
const razones = filas(porRazon);
const puntosSerie = filas(serie);
const estado = { producto: "regular", cveEnt: "", punto: null };

// ---------- Cabecera y filtros ----------
$("fecha-datos").textContent =
  `captura del ${fechaLarga(resumen.fecha)} · ${resumen.capturas} ${resumen.capturas === 1 ? "día" : "días"} de historial`;
const nombresEstado = [...new Map(estados.map((e) => [e.cve_ent, e.estado])).entries()].sort((a, b) =>
  a[1].localeCompare(b[1], "es"),
);
for (const [cve, nombre] of nombresEstado) $("estado").append(el("option", { value: cve, text: nombre }));

document.querySelectorAll('input[name="producto"]').forEach((r) =>
  r.addEventListener("change", () => {
    estado.producto = r.value;
    pintar();
  }),
);
$("estado").addEventListener("change", (ev) => {
  estado.cveEnt = ev.target.value;
  pintar({ encuadrar: true });
});

// ---------- Indicadores ----------
function seleccion() {
  const p = estado.producto;
  return estaciones.filter((e) => e[p] != null && (!estado.cveEnt || e.cve_ent === estado.cveEnt));
}

function pintarTarjetas(lista) {
  const p = estado.producto;
  const tope = TOPES[p];
  const precios = lista.map((e) => e[p]).sort((a, b) => a - b);
  const ambito = estado.cveEnt ? `en ${nombresEstado.find(([c]) => c === estado.cveEnt)[1]}` : "en el país";
  if (!precios.length) {
    ["t1-valor", "t2-valor", "t3-valor", "t4-valor"].forEach((id) => ($(id).textContent = "—"));
    return;
  }
  if (tope != null) {
    const arriba = precios.filter((v) => v > tope).length;
    $("t1-titulo").textContent = `${NOMBRE[p]} arriba de ${peso.format(tope)}`;
    $("t1-valor").textContent = pct((100 * arriba) / precios.length);
    $("t1-nota").textContent = `${entero.format(arriba)} de ${entero.format(precios.length)} estaciones ${ambito}`;
  } else {
    $("t1-titulo").textContent = "Premium no tiene tope";
    $("t1-valor").textContent = "—";
    $("t1-nota").textContent = "El acuerdo solo fija precio de referencia para Magna y diésel.";
  }
  const mediana = cuantil(precios, 0.5);
  $("t2-valor").textContent = peso.format(mediana);
  $("t2-nota").textContent = `${NOMBRE[p]} ${ambito}; mitad de las estaciones cobra menos`;
  $("t3-valor").textContent = `${peso.format(cuantil(precios, 0.1))}–${peso.format(cuantil(precios, 0.9))}`;
  $("t4-valor").textContent = entero.format(precios.length);
  $("t4-nota").textContent = `reportan precio de ${NOMBRE[p]} ${ambito}`;

  // Control: a nivel nacional, lo calculado aquí debe coincidir con DuckDB.
  if (!estado.cveEnt) {
    const sql = filas(resumen.nacional).find((f) => f.producto === p);
    if (sql && (sql.estaciones !== precios.length || Math.abs(sql.mediana - mediana) > 0.005)) {
      console.warn("La página y el pipeline no coinciden", { sql, pagina: { n: precios.length, mediana } });
    }
  }
}

// ---------- Mapa ----------
const mapa = L.map("mapa", { preferCanvas: true, zoomSnap: 0.25 });
// Teselas estándar de OpenStreetMap; en modo oscuro se invierten con CSS (estilos.css).
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  maxZoom: 19,
}).addTo(mapa);
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => pintar());
const capaEstaciones = L.layerGroup().addTo(mapa);
const capaPunto = L.layerGroup().addTo(mapa);
const marcadores = new Map();

function clases(lista) {
  const p = estado.producto;
  const tope = TOPES[p];
  if (tope != null) {
    return {
      clasificar: (v) => (v > tope ? "arriba" : v >= tope - 0.05 ? "en-tope" : "debajo"),
      leyenda: [
        ["debajo", `Debajo de ${peso.format(tope - 0.05)}`],
        ["en-tope", `En el tope (${peso.format(tope - 0.05)}–${peso.format(tope)})`],
        ["arriba", `Arriba de ${peso.format(tope)}`],
      ],
      color: { debajo: css("--debajo"), "en-tope": css("--en-tope"), arriba: css("--arriba") },
      orden: ["debajo", "en-tope", "arriba"],
    };
  }
  // Premium no tiene tope: cuartiles en una rampa de un solo tono. Si dos cortes empatan, se
  // funden en una clase para no mostrar clases vacías.
  const ordenados = lista.map((e) => e[p]).sort((a, b) => a - b);
  const cortes = ordenados.length ? [...new Set([0.25, 0.5, 0.75].map((q) => cuantil(ordenados, q)))] : [];
  const rampa = ["--rampa-1", "--rampa-2", "--rampa-3", "--rampa-4"].slice(3 - cortes.length);
  const orden = rampa.map((_, i) => `r${i}`);
  return {
    clasificar: (v) => {
      const i = cortes.findIndex((c) => v <= c);
      return `r${i === -1 ? cortes.length : i}`;
    },
    leyenda: orden.map((k, i) => [
      k,
      i < cortes.length ? `Hasta ${peso.format(cortes[i])}` : `Más de ${peso.format(cortes.at(-1) ?? 0)}`,
    ]),
    color: Object.fromEntries(orden.map((k, i) => [k, css(rampa[i])])),
    orden,
  };
}

function fichaEstacion(e) {
  const p = estado.producto;
  return el(
    "div",
    {},
    el("strong", { text: e[p] != null ? `${NOMBRE[p]} ${peso.format(e[p])}` : `Sin precio de ${NOMBRE[p]}` }),
    el("div", { text: e.nombre }),
    el("div", { text: `${e.municipio}, ${e.estado}` }),
    el(
      "div",
      { text: ["regular", "premium", "diesel"].filter((x) => e[x] != null).map((x) => `${NOMBRE[x]} ${peso.format(e[x])}`).join(" · ") },
    ),
  );
}

// Mismo tamaño para todas las clases: un punto más grande exageraría cuántas hay.
const radioPorZoom = () => {
  const z = mapa.getZoom();
  return z < 6 ? 2 : z < 8 ? 3 : z < 11 ? 4 : 6;
};
mapa.on("zoomend", () => {
  const r = radioPorZoom();
  capaEstaciones.eachLayer((m) => m.setRadius(r));
});
const limitesPais = L.latLngBounds(estaciones.map((e) => [e.lat, e.lon]));

function pintarMapa(lista, encuadrar) {
  const { clasificar, leyenda, color, orden } = clases(lista);
  const radio = radioPorZoom();
  const superficie = css("--superficie");
  capaEstaciones.clearLayers();
  marcadores.clear();
  const grupos = Object.fromEntries(orden.map((k) => [k, []]));
  for (const e of lista) grupos[clasificar(e[estado.producto])].push(e);
  for (const k of orden) {
    for (const e of grupos[k]) {
      const m = L.circleMarker([e.lat, e.lon], {
        radius: radio, color: superficie, weight: 1, fillColor: color[k], fillOpacity: 0.95,
      }).bindTooltip(() => fichaEstacion(e), { direction: "top", offset: [0, -4] });
      m.addTo(capaEstaciones);
      marcadores.set(e.place_id, m);
    }
  }
  const ul = $("leyenda");
  ul.replaceChildren(
    ...leyenda.map(([k, texto]) =>
      el("li", {}, el("span", { class: "punto", style: `background:${color[k]}` }), `${texto} (${entero.format(grupos[k].length)})`),
    ),
  );
  if (encuadrar) {
    if (estado.cveEnt && lista.length) mapa.fitBounds(L.latLngBounds(lista.map((e) => [e.lat, e.lon])), { padding: [20, 20] });
    else if (!estado.cveEnt) mapa.fitBounds(limitesPais, { padding: [10, 10] });
  }
}

// ---------- Cerca de mí ----------
function fijarPunto(lat, lon, origen) {
  estado.punto = { lat, lon, origen };
  capaPunto.clearLayers();
  L.circleMarker([lat, lon], { radius: 9, color: css("--tinta"), weight: 3, fill: false }).addTo(capaPunto);
  buscarCerca();
}

function buscarCerca() {
  const lista = $("cerca-lista");
  lista.replaceChildren();
  if (!estado.punto) return;
  const p = estado.producto;
  const radio = Number($("radio").value);
  const cerca = estaciones
    .filter((e) => e[p] != null)
    .map((e) => ({ e, km: distanciaKm(estado.punto, e) }))
    .filter((x) => x.km <= radio)
    .sort((a, b) => a.e[p] - b.e[p] || a.km - b.km);
  const origen = estado.punto.origen === "gps" ? "de tu ubicación" : "del punto marcado";
  if (!cerca.length) {
    $("cerca-estado").textContent = `No hay estaciones con ${NOMBRE[p]} a menos de ${radio} km ${origen}. Prueba un radio mayor.`;
    return;
  }
  $("cerca-estado").textContent =
    `${entero.format(cerca.length)} estaciones con ${NOMBRE[p]} a menos de ${radio} km ${origen}. ` +
    (cerca.length > 10 ? "Estas son las 10 más baratas:" : "De la más barata a la más cara:");
  for (const { e, km } of cerca.slice(0, 10)) {
    const ruta = `https://www.google.com/maps/dir/?api=1&destination=${e.lat},${e.lon}`;
    lista.append(
      el(
        "li",
        {},
        el("span", { class: "precio", text: peso.format(e[p]) }),
        el("span", { class: "nombre", text: e.nombre }),
        el("button", {
          type: "button", class: "ver", text: "Ver",
          onclick: () => {
            mapa.setView([e.lat, e.lon], 16);
            marcadores.get(e.place_id)?.openTooltip();
          },
        }),
        el(
          "span",
          { class: "detalle" },
          `${decimal1.format(km)} km · ${e.municipio} · `,
          el("a", { href: ruta, target: "_blank", rel: "noopener", text: "Cómo llegar" }),
        ),
      ),
    );
  }
}

$("ubicarme").addEventListener("click", () => {
  if (!navigator.geolocation) {
    $("cerca-estado").textContent = "Tu navegador no permite obtener la ubicación. Haz clic en el mapa.";
    return;
  }
  $("cerca-estado").textContent = "Buscando tu ubicación…";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      fijarPunto(pos.coords.latitude, pos.coords.longitude, "gps");
      mapa.setView([pos.coords.latitude, pos.coords.longitude], 13);
    },
    () => ($("cerca-estado").textContent = "No se pudo obtener tu ubicación. Haz clic en el mapa para elegir un punto."),
    { timeout: 10000, maximumAge: 300000 },
  );
});
$("radio").addEventListener("change", buscarCerca);
mapa.on("click", (ev) => fijarPunto(ev.latlng.lat, ev.latlng.lng, "mapa"));

// ---------- Tablas ----------
function celdaBarra(valor, maximo) {
  const ancho = maximo > 0 ? Math.max(0, (100 * valor) / maximo) : 0;
  return el(
    "td",
    {},
    el(
      "div",
      { class: "barra" },
      el("div", { class: "barra-pista" }, el("div", { class: "barra-relleno", style: `width:${ancho}%` })),
      el("span", { class: "barra-valor", text: pct(valor) }),
    ),
  );
}

function tabla(nodo, columnas, datos) {
  // columnas: [titulo, clase, (fila) => Node | string]
  nodo.replaceChildren(
    el("thead", {}, el("tr", {}, ...columnas.map(([t, c]) => el("th", { class: c || "", scope: "col", text: t })))),
    el(
      "tbody",
      {},
      ...datos.map((f) =>
        el(
          "tr",
          {},
          ...columnas.map(([, c, valor]) => {
            const v = valor(f);
            return v instanceof Node ? v : el("td", { class: c || "", text: v });
          }),
        ),
      ),
    ),
  );
}

function pintarEstados() {
  const p = estado.producto;
  const conTope = TOPES[p] != null;
  const datos = estados
    .filter((e) => e.producto === p)
    .sort((a, b) => (conTope ? b.pct_arriba - a.pct_arriba : 0) || b.mediana - a.mediana);
  $("estados-titulo").textContent = conTope ? `Estaciones arriba del tope por estado · ${NOMBRE[p]}` : `Precio por estado · ${NOMBRE[p]}`;
  $("estados-nota").textContent = "Densidad con la población del Censo 2020 (INEGI).";
  const maximo = Math.max(...datos.map((d) => d.pct_arriba ?? 0));
  tabla($("tabla-estados"), [
    ["Estado", "", (f) => (f.cve_ent === estado.cveEnt ? el("td", {}, el("strong", { text: f.estado })) : f.estado)],
    ...(conTope ? [[`% arriba de ${peso.format(TOPES[p])}`, "", (f) => celdaBarra(f.pct_arriba, maximo)]] : []),
    ["Mediana", "num", (f) => peso.format(f.mediana)],
    ["Mínimo", "num", (f) => peso.format(f.minimo)],
    ["Máximo", "num", (f) => peso.format(f.maximo)],
    [`Estaciones con ${NOMBRE[p]}`, "num", (f) => entero.format(f.estaciones)],
    ["Estaciones por 100 mil hab.", "num", (f) => decimal1.format(f.estaciones_por_100k_hab)],
  ], datos);
}

function pintarMunicipios() {
  const p = estado.producto;
  const conTope = TOPES[p] != null;
  const todos = municipios.filter((m) => m.producto === p && (!estado.cveEnt || m.cvegeo.startsWith(estado.cveEnt)));
  const ordenables = todos.filter((m) => m.ordenable);
  const datos = ordenables
    .sort((a, b) => (conTope ? b.pct_arriba - a.pct_arriba : 0) || b.mediana - a.mediana || b.estaciones - a.estaciones)
    .slice(0, 15);
  $("municipios-titulo").textContent = conTope ? "Municipios con más estaciones arriba del tope" : "Municipios con Premium más cara";
  $("municipios-nota").textContent =
    `Solo municipios con 10 estaciones o más (${entero.format(ordenables.length)} de ${entero.format(todos.length)}). Se muestran 15.`;
  const maximo = Math.max(...datos.map((d) => d.pct_arriba ?? 0));
  tabla($("tabla-municipios"), [
    ["Municipio", "", (f) => `${f.municipio}, ${nombres[f.cvegeo][1]}`],
    ...(conTope ? [["% arriba", "", (f) => celdaBarra(f.pct_arriba, maximo)]] : []),
    ["Mediana", "num", (f) => peso.format(f.mediana)],
    ["Estaciones", "num", (f) => entero.format(f.estaciones)],
  ], datos);
}

function pintarRazones() {
  const p = estado.producto;
  const conTope = TOPES[p] != null;
  const datos = razones.filter((r) => r.producto === p).slice(0, 15);
  const maximo = Math.max(...datos.map((d) => d.pct_arriba ?? 0));
  tabla($("tabla-razones"), [
    ["Razón social", "", (f) => f.razon_social],
    ["Estaciones", "num", (f) => entero.format(f.estaciones)],
    ["Estados", "num", (f) => entero.format(f.estados)],
    ...(conTope ? [["% arriba", "", (f) => celdaBarra(f.pct_arriba, maximo)]] : []),
    ["Mediana", "num", (f) => peso.format(f.mediana)],
  ], datos);
}

// ---------- Serie diaria ----------
const tooltip = $("tooltip");
function pintarSerie() {
  const p = estado.producto;
  const conTope = TOPES[p] != null;
  const datos = puntosSerie.filter((s) => s.producto === p);
  const contenedor = $("serie");
  $("serie-titulo").textContent = conTope ? `% de estaciones arriba del tope · ${NOMBRE[p]}` : `Precio mediano nacional · ${NOMBRE[p]}`;
  $("serie-nota").textContent = "Nacional, una captura por día.";
  if (datos.length < 2) {
    contenedor.replaceChildren(
      el("p", {
        class: "parrafo",
        text: `La captura diaria empezó el ${fechaLarga(resumen.primera_fecha)}. Con ${datos.length} captura todavía no hay una serie que mostrar; la gráfica aparece a partir del segundo día.`,
      }),
    );
    return;
  }
  const valor = (d) => (conTope ? d.pct_arriba : d.mediana);
  const formato = conTope ? pct : (v) => peso.format(v);
  const W = 640, H = 240, m = { t: 12, r: 16, b: 28, l: 56 };
  const ys = datos.map(valor);
  const yMin = conTope ? 0 : Math.min(...ys) - 0.1;
  const yMax = Math.max(...ys) * (conTope ? 1.15 : 1) + (conTope ? 0 : 0.1);
  const x = (i) => m.l + (i * (W - m.l - m.r)) / (datos.length - 1);
  const y = (v) => H - m.b - ((v - yMin) * (H - m.t - m.b)) / (yMax - yMin || 1);
  const ns = "http://www.w3.org/2000/svg";
  const svgEl = (t, a = {}) => {
    const n = document.createElementNS(ns, t);
    for (const [k, v] of Object.entries(a)) n.setAttribute(k, v);
    return n;
  };
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Serie diaria: ${datos.length} capturas` });
  const reticula = svgEl("g", { class: "reticula" });
  const eje = svgEl("g", { class: "eje" });
  for (let k = 0; k <= 4; k++) {
    const v = yMin + ((yMax - yMin) * k) / 4;
    reticula.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }));
    const t = svgEl("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end" });
    t.textContent = formato(v);
    eje.append(t);
  }
  for (const i of [0, datos.length - 1]) {
    const t = svgEl("text", { x: x(i), y: H - 8, "text-anchor": i === 0 ? "start" : "end" });
    t.textContent = new Date(`${datos[i].fecha}T12:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "short" });
    eje.append(t);
  }
  const linea = svgEl("path", { class: "linea", d: datos.map((d, i) => `${i ? "L" : "M"}${x(i)},${y(valor(d))}`).join("") });
  const cruz = svgEl("line", { class: "cruz", y1: m.t, y2: H - m.b, visibility: "hidden" });
  const marca = svgEl("circle", { class: "marca", r: 4, visibility: "hidden" });
  const zona = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent", tabindex: 0 });
  const mostrar = (i, cx, cy) => {
    const d = datos[i];
    cruz.setAttribute("x1", x(i)); cruz.setAttribute("x2", x(i)); cruz.setAttribute("visibility", "visible");
    marca.setAttribute("cx", x(i)); marca.setAttribute("cy", y(valor(d))); marca.setAttribute("visibility", "visible");
    tooltip.replaceChildren(el("strong", { text: formato(valor(d)) }), el("span", { text: `${fechaLarga(d.fecha)} · ${entero.format(d.estaciones)} estaciones` }));
    tooltip.hidden = false;
    tooltip.style.left = `${cx + 14}px`;
    tooltip.style.top = `${cy - 10}px`;
  };
  zona.addEventListener("pointermove", (ev) => {
    const caja = svg.getBoundingClientRect();
    const px = ((ev.clientX - caja.left) * W) / caja.width;
    const i = Math.max(0, Math.min(datos.length - 1, Math.round(((px - m.l) * (datos.length - 1)) / (W - m.l - m.r))));
    mostrar(i, ev.clientX, ev.clientY);
  });
  zona.addEventListener("focus", () => {
    const caja = svg.getBoundingClientRect();
    mostrar(datos.length - 1, caja.right - 160, caja.top + 20);
  });
  const ocultar = () => {
    tooltip.hidden = true;
    cruz.setAttribute("visibility", "hidden");
    marca.setAttribute("visibility", "hidden");
  };
  zona.addEventListener("pointerleave", ocultar);
  zona.addEventListener("blur", ocultar);
  svg.append(reticula, eje, linea, cruz, marca, zona);
  contenedor.replaceChildren(svg);
}

// ---------- Pronóstico y calidad ----------
function pintarPrediccion() {
  const p = estado.producto;
  if (prediccion.estado !== "evaluado") {
    $("prediccion-texto").textContent = `${prediccion.mensaje} Primera captura: ${fechaLarga(resumen.primera_fecha)}.`;
    return;
  }
  const r = prediccion.productos[p];
  $("prediccion-texto").textContent =
    `Con ${prediccion.capturas} capturas, el modelo con menor error para ${NOMBRE[p]} es «${r.mejor_modelo}» ` +
    `(error medio ${peso.format(r.mae[r.mejor_modelo])}). Mediana esperada en ${prediccion.horizonte_capturas} días: ` +
    `${peso.format(r.pronostico.at(-1))}.`;
}

function pintarCalidad() {
  const v = resumen.validacion_precios;
  const e = resumen.estaciones;
  const filasCalidad = [
    ["Estaciones en el catálogo", entero.format(e.catalogo)],
    ["Ubicadas en un municipio", `${entero.format(e.ubicadas)} (${entero.format(e.ubicadas_por_cercania)} por cercanía)`],
    ...Object.entries(e.rechazadas).map(([k, n]) => [`Estaciones descartadas: ${MOTIVOS[k] ?? k}`, entero.format(n)]),
    ["Precios leídos", entero.format(v.leidas)],
    ["Precios válidos con ubicación", entero.format(v.validas)],
    ["Duplicados idénticos descartados", entero.format(v.duplicados_identicos_descartados)],
    ...Object.keys(MOTIVOS).filter((k) => v[k] > 0).map((k) => [`Precios rechazados: ${MOTIVOS[k]}`, entero.format(v[k])]),
    ["KPIs nacionales: pandas = SQL", Object.values(resumen.verificacion_pandas_sql).every((x) => x.coinciden) ? "Sí, en los 3 combustibles" : "No"],
  ];
  $("calidad").replaceChildren(...filasCalidad.map(([t, d]) => el("div", {}, el("dt", { text: t }), el("dd", { text: d }))));
  $("fuentes").textContent =
    `Fuentes: precios y estaciones de la CRE/CNE (publicación externa, captura ${resumen.captura_utc}); ` +
    `límites municipales: ${resumen.fuente_geometria}; población: INEGI, Censo de Población y Vivienda 2020.`;
}

function pintar({ encuadrar = false } = {}) {
  const lista = seleccion();
  pintarTarjetas(lista);
  pintarMapa(lista, encuadrar);
  pintarEstados();
  pintarMunicipios();
  pintarRazones();
  pintarSerie();
  pintarPrediccion();
  buscarCerca();
}

mapa.fitBounds(limitesPais, { padding: [10, 10] });
pintarCalidad();
pintar();
