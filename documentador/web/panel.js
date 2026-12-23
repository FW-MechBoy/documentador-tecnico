"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const cant = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const S = { temas: [], tema: localStorage.getItem("tema") || "", vista: localStorage.getItem("vista") || "videos", datos: null, herr: false, tarea: null, vistaTarea: null, elegidos: null };
const nuevoE = () => ({ ed: null, prob: [], sel: null, marcados: new Set(), deshacer: [], foto: null, cap: null, zona: null, herr: "tapar", pend: null, error: "" });
let E = nuevoE();

async function api(ruta, cuerpo) {
  const r = await fetch(ruta, cuerpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-Panel": "1" }, body: JSON.stringify(cuerpo) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error ? srv(d.error) : T`Error ${r.status}`);
  return d;
}
function aviso(txt, error = false) {
  const a = $("#aviso"); a.textContent = txt; a.className = "ver" + (error ? " error" : "");
  clearTimeout(aviso.t); aviso.t = setTimeout(() => (a.className = ""), error ? 6000 : 2600);
}
const intentar = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { aviso(e instanceof TypeError ? T`El panel no responde. Abrilo de nuevo con Panel.` : e.message, true); } };
const abrir = intentar(async (que, video = "") => { await api("/api/abrir", { que, tema: S.tema, video }); });
const q = (o) => new URLSearchParams({ t: S.tema, ...o });

// ---------- estado general ----------
async function cargarEstado() {
  const e = await api("/api/estado");
  S.temas = e.temas; S.herr = e.herramientas;
  if (!S.temas.includes(S.tema)) S.tema = S.temas[0] || "";
  $("#temas").innerHTML = S.temas.map((t) => `<button aria-current="${t === S.tema}" data-tema="${esc(t)}">${esc(t)}</button>`).join("")
    || `<p style="padding:0 10px;font-size:13px">${T`Todavía no hay temas.`}</p>`;
  const ok = S.herr;
  $("#herr").innerHTML = ok ? `<i style="background:#4FB386"></i><span>${T`Todo listo para trabajar.`}</span>`
    : `<i style="background:#E0A43A"></i><span>${T`Faltan las herramientas. Corré <b>instalar.py</b> una vez.`}</span>`;
}
async function cargarTema(conEdicion = true) {
  if (!S.tema) { S.datos = null; E = nuevoE(); return dibujar(); }
  const tema = S.tema, d = await api("/api/tema?" + q({}));
  const e = conEdicion ? await api("/api/edicion?" + q({})) : null;
  if (tema !== S.tema) return; // se cambió de tema mientras cargaba
  S.datos = d;
  if (e) { const { sel, cap } = E; E = { ...nuevoE(), ed: e.edicion, prob: e.problemas, sel, cap }; }
  if (!S.elegidos || S.elegidos.tema !== tema) S.elegidos = { tema, set: new Set(listos().map((v) => v.id)) };
  dibujar();
}
const listos = () => (S.datos?.videos || []).filter((v) => v.listo).sort((x, y) => (x.archivo || "").localeCompare(y.archivo || "") || x.n - y.n);

// ---------- borrador ----------
const uid = () => Math.random().toString(16).slice(2, 10);
const dentro = () => (E.ed?.procesos || []).filter((p) => p.incluir);
const conCaptura = (s) => s.incluir && s.cuadro && !s.sin_captura;
const claves = () => [...new Set(dentro().flatMap((p) => p.pasos.filter(conCaptura).map((s) => `${s.video}/${s.cuadro}`)))];
const cap = (k) => (E.ed.capturas[k] ||= { tapar: [], recuadros: [], recorte: null, lista: false });
const vistas = () => claves().filter((k) => E.ed.capturas[k]?.lista).length;
const mini = (v, n) => S.datos.videos.find((x) => x.id === v)?.tira.find((c) => c.n === n);
const urlMini = (v, n) => mini(v, n)?.url || "/api/captura?" + q({ v, n });
const minuto = (n) => { const s = (n - 1) * 2; return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };

const FOTOS = 60;
const foto = () => JSON.stringify(E.ed);
function apilar(f) { E.deshacer.push(f); if (E.deshacer.length > FOTOS) E.deshacer.shift(); const b = $("#deshacer"); if (b) b.disabled = false; }
/** Cambio que reordena o saca algo: queda en Deshacer, se guarda y se vuelve a dibujar. */
function cambiar(fn, msj) { apilar(foto()); fn(); guardar(); dibujar(); if (msj) aviso(msj); }
function deshacer() { const f = E.deshacer.pop(); if (!f) return; E.ed = JSON.parse(f); E.zona = null; guardar(); dibujar(); aviso(T`Se deshizo el último cambio`); }

function marcarGuardado() {
  const g = $("#guardado"); if (!g) return;
  g.textContent = E.error ? T`No se guardó` : E.pend ? T`Guardando…` : T`Guardado`; g.classList.toggle("mal", !!E.error); g.title = E.error;
}
function guardar() { clearTimeout(guardar.t); E.pend = { tema: S.tema, e: E }; guardar.t = setTimeout(enviarGuardado, 500); marcarGuardado(); }
let cola = Promise.resolve();
/** Los guardados van de a uno y en orden: el último siempre gana. */
function enviarGuardado() {
  clearTimeout(guardar.t);
  const p = E.pend; if (!p) return cola;
  E.pend = null;
  const datos = JSON.parse(JSON.stringify(p.e.ed));
  cola = cola.then(async () => {
    try { const r = await api("/api/edicion", { tema: p.tema, accion: "guardar", datos }); p.e.error = ""; p.e.prob = r.problemas; }
    catch (e) { p.e.error = e.message; if (p.e === E) aviso(T`No se pudo guardar: ` + e.message, true); }
    if (p.e === E) { marcarGuardado(); pintarProblemas(); pintarEtapas(); }
  });
  return cola;
}

// ---------- los cuatro pasos ----------
function estadoEtapas() {
  const d = S.datos, l = listos().length, ks = E.ed ? claves().length : 0, v = E.ed ? vistas() : 0, prob = E.prob.length;
  const docs = d?.documentos?.length || 0;
  return [
    ["videos", T`Videos`, !d?.videos.length ? T`Sin videos` : l === d.videos.length ? cant(l, T`listo`, T`listos`) : T`${l} de ${d.videos.length} listos`, l > 0],
    ["revisar", T`Revisar`, !E.ed ? T`Sin borrador` : prob ? cant(prob, T`texto por corregir`, T`textos por corregir`) : cant(dentro().length, T`proceso`, T`procesos`), !!E.ed && !prob && dentro().length > 0],
    ["tapar", T`Tapar datos`, !E.ed ? T`Sin capturas` : ks ? T`${v} de ${ks} miradas` : T`Sin capturas`, ks > 0 && v === ks],
    ["descargar", T`Descargar`, docs ? T`DOCX y PDF listos` : T`DOCX y PDF`, docs > 0],
  ];
}
function pintarEtapas() {
  $("#etapas").innerHTML = S.datos ? estadoEtapas().map(([k, n, sub, ok], i) =>
    `<button data-vista="${k}" class="${ok ? "hecha" : ""}" ${S.vista === k ? 'aria-current="step"' : ""}><i>${ok && S.vista !== k ? "✓" : i + 1}</i><span><b>${n}</b><small>${sub}</small></span></button>`).join("") : "";
}
const VISTAS = { videos: vistaVideos, revisar: vistaRevisar, tapar: vistaTapar, descargar: vistaDescargar, pendientes: vistaPendientes, ayuda: vistaAyuda };
function dibujar() {
  if (!VISTAS[S.vista]) S.vista = "videos";
  const d = S.datos, v = $("#vista");
  $("#titulo").textContent = d ? d.tema : T`Documentador técnico`;
  const np = E.ed?.pendientes.length || 0;
  $("#nPend").textContent = np; $("#nPend").hidden = !np;
  $$(".aparte button").forEach((b) => b.setAttribute("aria-current", b.dataset.vista === S.vista));
  $$("#temas button").forEach((b) => b.setAttribute("aria-current", b.dataset.tema === S.tema));
  pintarEtapas();
  v.className = ["revisar", "tapar"].includes(S.vista) ? "" : "angosta";
  if (!d && S.vista !== "ayuda") { v.innerHTML = `<div class="vacio"><h2>${T`Empezá creando un tema`}</h2><p>${T`Cada tema es un manual. Por ejemplo: Oracle RMAN o Networker.`}</p><button class="btn prim" id="vTema">${T`Crear un tema`}</button></div>`; $("#vTema").onclick = nuevoTema; return; }
  VISTAS[S.vista](v, d);
}
function irA(vista) { S.vista = vista; localStorage.setItem("vista", vista); dibujar(); scrollTo(0, 0); }

// ---------- 1. Videos ----------
const PERFILES = ["Infraestructura", "Backup", "FortiGate", "FortiSIEM", "FortiAnalyzer", "FortiManager"];
const idiomaManual = () => E.ed?.idioma || localStorage.getItem("idiomaManual") || IDIOMA;

function vistaVideos(el, d) {
  const l = listos(), hay = d.videos.length;
  el.innerHTML = `<div class="soltar${hay ? "" : " grande"}" id="soltar"><div><h2>${T`Arrastrá acá uno o varios videos`}</h2><p>${T`Se transcriben y se separan los momentos en que cambia la pantalla. Todo queda en esta PC.`}</p></div><button class="btn${hay ? "" : " prim"}" id="elegirVideos">${T`Elegir videos`}</button></div>
  ${[...d.videos].reverse().map((v) => {
    const listo = l.includes(v);
    return `<article class="video" data-video="${v.id}">
      <div class="video-cab"><label>${listo ? `<input type="checkbox" ${S.elegidos.set.has(v.id) ? "checked" : ""}>` : ""}<h2>${T`Video ${v.n}`}</h2></label>
        <span class="meta">${esc(v.archivo || T`archivo desconocido`)}${v.duracion ? T`, dura ${v.duracion}` : ""}${v.momentos ? T`, ${v.momentos} momentos` : ""}</span></div>
      <div class="tira-marco">${v.tira.length
        ? `<div class="tira">${v.tira.map((c) => `<a class="cuadro" href="${v.visor}#c${c.n}" target="_blank" title="${T`Ver el minuto ${c.t} con lo que se dijo`}"><img loading="lazy" src="${c.url}" alt="${T`Minuto ${c.t}`}"><span>${c.t}</span></a>`).join("")}</div>`
        : `<div class="tira-vacia">${v.existe ? `${T`Falta prepararlo.`} <button class="btn chico prim" data-acc="preparar">${T`Preparar ahora`}</button>` : T`Los cuadros de este video no están en esta PC. Arrastrá la grabación original para volver a prepararlo.`}</div>`}</div>
      <div class="video-acc">
        ${v.visor ? `<a class="btn chico" href="${v.visor}" target="_blank">${T`Ver cuadros y diálogo`}</a>` : ""}
        ${v.existe ? `<button class="btn chico" data-acc="abrir-video">${T`Reproducir`}</button>` : ""}
        ${listo ? `<details class="mas"><summary>${T`Más opciones`}</summary>
          <div class="fila-mas"><button class="btn chico" data-acc="carpeta">${T`Carpeta de trabajo`}</button><button class="btn chico" data-acc="visor">${T`Rehacer el visor`}</button></div></details>` : ""}

      </div></article>`; }).join("")}
  ${l.length ? `<div class="barra-accion"><p id="queElegi"></p><label>${T`Tipo de manual `}<select id="perfil">${PERFILES.map((p) => `<option value="${p}" ${p === (E.ed?.perfil || localStorage.getItem("perfil")) ? "selected" : ""}>${tr(p)}</option>`).join("")}</select></label>
    <label>${T`Idioma del manual `}<select id="idiomaManual">${[["es", "Español"], ["en", "English"]].map(([k, n]) => `<option value="${k}" ${k === idiomaManual() ? "selected" : ""}>${n}</option>`).join("")}</select></label>
    <button class="btn" id="sinIA">${T`Escribirlo yo`}</button><button class="btn prim" id="analizar">${T`Armar el borrador`}</button></div>` : ""}`;

  $("#elegirVideos").onclick = intentar(async () => {
    aviso(T`Elegí los videos en la ventana que se abrió`);
    const { rutas } = await api("/api/elegir_videos", { tema: S.tema, idioma: IDIOMA });
    if (rutas.length) await tarea("/api/preparar", { rutas });
  });
  const elegidos = () => l.filter((v) => S.elegidos.set.has(v.id)).map((v) => v.id);
  const pintar = () => {
    if (!l.length) return;
    const n = elegidos().length;
    $("#queElegi").innerHTML = !n ? T`Marcá los videos que van en el manual.` : `<b>${n === 1 ? T`Un video` : T`Un solo manual con ${n} videos`}</b>${T`, en el orden en que se grabaron.`} ${E.ed ? T`Reemplaza el borrador actual.` : T`La IA de esta PC propone los pasos y después los revisás.`}`;
    $("#analizar").disabled = !n;
  };
  pintar();
  if (l.length) {
    $("#perfil").onchange = (e) => localStorage.setItem("perfil", e.target.value);
    $("#idiomaManual").onchange = (e) => localStorage.setItem("idiomaManual", e.target.value);
    $("#analizar").onclick = () => {
      if (E.ed && !confirm(T`El borrador actual se reemplaza por uno nuevo, con lo que hayas corregido. Queda una copia en la carpeta de trabajo del panel. ¿Seguir?`)) return;
      tarea("/api/analizar", { videos: elegidos(), perfil: $("#perfil").value, idioma: $("#idiomaManual").value });
    };
    $("#sinIA").onclick = empezarSinIA;
  }
  $$(".video", el).forEach((a) => {
    const v = d.videos.find((x) => x.id === a.dataset.video), chk = $(".video-cab input", a);
    if (chk) chk.onchange = () => { S.elegidos.set[chk.checked ? "add" : "delete"](v.id); pintar(); };
    $$("[data-acc]", a).forEach((b) => (b.onclick = () => ({
      preparar: () => tarea("/api/preparar", { rutas: [v.ruta] }), "abrir-video": () => abrir("video", v.id), carpeta: () => abrir("trabajo", v.id),
      visor: () => tarea("/api/visor", { video: v.id }),
    })[b.dataset.acc]()));
  });
}
const empezarSinIA = intentar(async () => {
  if (E.ed && !confirm(T`El borrador actual se reemplaza por uno vacío. Queda una copia en la carpeta de trabajo del panel. ¿Seguir?`)) return;
  await enviarGuardado();
  const r = await api("/api/edicion", { tema: S.tema, accion: "nueva", idioma: $("#idiomaManual")?.value || idiomaManual() });
  E = { ...nuevoE(), ed: r.edicion, prob: r.problemas }; irA("revisar");
});

// Arrastrar: el navegador no dice de qué carpeta viene el archivo. El panel lo busca; si no lo encuentra, lo copia.
const VIDEO = /\.(mp4|mkv|mov|webm)$/i;
const recibir = intentar(async (archivos) => {
  if (!S.tema) throw Error(T`Primero creá un tema.`);
  const tema = S.tema, vids = archivos.filter((f) => VIDEO.test(f.name)).sort((x, y) => x.name.localeCompare(y.name)), rutas = [];
  if (!vids.length) throw Error(T`Eso no es un video. Sirven mp4, mkv, mov y webm.`);
  for (const f of vids) {
    let { ruta } = await api("/api/ubicar", { tema, nombre: f.name, tamano: f.size });
    if (!ruta) ruta = await subir(tema, f);
    rutas.push(ruta);
  }
  if (tema === S.tema) { S.vista = "videos"; await tarea("/api/preparar", { rutas }); }
});
const subir = (tema, f) => new Promise((ok, mal) => {
  const x = new XMLHttpRequest(); x.open("POST", "/api/subir?" + new URLSearchParams({ t: tema, nombre: f.name })); x.setRequestHeader("X-Panel", "1");
  x.upload.onprogress = (e) => aviso(T`Copiando ${f.name}: ${Math.round(e.loaded / e.total * 100)} %`);
  x.onload = () => { const r = JSON.parse(x.responseText || "{}"); x.status === 200 ? ok(r.ruta) : mal(Error(r.error ? srv(r.error) : T`No se pudo copiar el video.`)); };
  x.onerror = () => mal(Error(T`Se cortó la copia del video. Probá de nuevo.`));
  x.send(f);
});
const conArchivos = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
addEventListener("dragover", (e) => { if (conArchivos(e)) { e.preventDefault(); $("#soltar")?.classList.add("encima"); } });
addEventListener("dragleave", (e) => { if (!e.relatedTarget) $("#soltar")?.classList.remove("encima"); });
addEventListener("drop", (e) => { if (conArchivos(e)) { e.preventDefault(); $("#soltar")?.classList.remove("encima"); recibir([...e.dataTransfer.files]); } });

// ---------- 2. Revisar ----------
const CAMPO = { titulo: T`Título del proceso`, objetivo: T`Objetivo`, donde: T`Dónde se hace`, verificacion: T`Cómo se verifica`, accion: T`Qué hay que hacer`, epigrafe: T`Texto al pie de la captura`, nota: T`Texto del recuadro` };
const NOTAS = { aclaracion: T`Aclaración`, recomendacion: T`Recomendación`, obs: T`Observación` };
const campo = (c, valor, { largo = false, max = 1000, clase = "", dato = "" } = {}) =>
  `<label class="campo ${clase}" data-campo="${c}" ${dato}><span>${CAMPO[c] || T`Título del manual`}</span>${largo ? `<textarea rows="1" maxlength="${max}">${esc(valor)}</textarea>` : `<input maxlength="${max}" value="${esc(valor)}">`}<em></em></label>`;
const textoProblema = (x) => x.tipo === "vacio" ? T`Falta completar este texto.` : T`«${x.palabra}» puede revelar un dato. Cambialo por el rol del equipo o por otra palabra.`;

function sinBorrador(el) {
  const l = listos().length;
  el.innerHTML = `<div class="vacio"><h2>${T`Todavía no hay un borrador para revisar`}</h2>
    <p>${l ? T`Volvé a Videos y tocá «Armar el borrador», o escribilo vos eligiendo las capturas.` : T`Primero prepará un video.`}</p>
    <div class="fila-mas" style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap"><button class="btn prim" id="aVideos">${T`Ir a Videos`}</button>${l ? `<button class="btn" id="sinIA2">${T`Escribirlo yo`}</button>` : ""}</div></div>`;
  $("#aVideos").onclick = () => irA("videos");
  if ($("#sinIA2")) $("#sinIA2").onclick = empezarSinIA;
}

function vistaRevisar(el) {
  if (!E.ed) return sinBorrador(el);
  const ps = E.ed.procesos;
  if (!ps.some((p) => p.id === E.sel)) E.sel = (dentro()[0] || ps[0])?.id;
  E.marcados = new Set([...E.marcados].filter((id) => ps.some((p) => p.id === id)));
  const arriba = $(".lista ol", el)?.scrollTop || 0;
  let n = 0;
  el.innerHTML = `<div class="barra-ed">${campo("titulo_manual", E.ed.titulo, { max: 180 })}
      <button class="btn" id="deshacer" ${E.deshacer.length ? "" : "disabled"}>${T`Deshacer`}</button><button class="btn" id="siguienteProb" hidden></button><span class="guardado" id="guardado" aria-live="polite"></span>
      <button class="btn prim" id="aTapar" style="margin-left:auto">${T`Seguir: tapar datos`}</button></div>
    <div class="revisar"><aside class="lista" aria-label="${T`Procesos`}">
      <div class="lista-herr"><input type="checkbox" id="todos" aria-label="${T`Marcar todos`}" title="${T`Marcar todos`}"><button class="btn chico" id="unir">${T`Unir`}</button><button class="btn chico" id="sacar">${T`Sacar`}</button><button class="btn chico" id="parecidos" title="${T`Une los procesos que tienen casi el mismo título`}">${T`Juntar parecidos`}</button><button class="btn chico" id="nuevoProc">${T`Nuevo`}</button></div>
      <ol>${ps.map((p) => `<li data-id="${p.id}" draggable="true" class="${p.id === E.sel ? "sel" : ""} ${p.incluir ? "" : "fuera"}"><input type="checkbox" aria-label="${T`Marcar ${esc(p.titulo)}`}" ${E.marcados.has(p.id) ? "checked" : ""}>
        <button class="ir" ${p.id === E.sel ? 'aria-current="true"' : ""}><span>${p.incluir ? ++n + ". " : ""}${esc(p.titulo || T`Sin título`)}</span><small>${p.incluir ? cant(p.pasos.filter((s) => s.incluir).length, T`paso`, T`pasos`) : T`afuera`}</small></button><i class="punto" hidden title="${T`Tiene textos por corregir`}"></i></li>`).join("")}</ol></aside>
      <div class="ficha-proc" id="ficha"></div></div>`;
  $(".lista ol", el).scrollTop = arriba;
  fichaProceso($("#ficha"));

  $("#deshacer").onclick = deshacer; $("#aTapar").onclick = () => irA("tapar");
  const marcados = () => ps.filter((p) => E.marcados.has(p.id));
  const botones = () => {
    const m = marcados(); $("#unir").disabled = m.length < 2; $("#sacar").disabled = !m.length;
    $("#sacar").textContent = m.length && m.every((p) => !p.incluir) ? T`Volver a incluir` : T`Sacar`;
    $("#todos").checked = m.length > 0 && m.length === ps.length; $("#todos").indeterminate = m.length > 0 && m.length < ps.length;
    $("#unir").textContent = m.length > 1 ? T`Unir ${m.length}` : T`Unir`;
  };
  botones();
  $("#unir").onclick = () => { const m = marcados(); cambiar(() => { unir(m); E.sel = m[0].id; E.marcados.clear(); }, T`Se unieron ${m.length} procesos`); };
  $("#sacar").onclick = () => { const m = marcados(), a = m.every((p) => !p.incluir); cambiar(() => { m.forEach((p) => (p.incluir = a)); E.marcados.clear(); }, a ? T`Vuelven al manual` : T`Quedan afuera del manual. No se borran.`); };
  $("#parecidos").onclick = () => { const f = foto(), k = juntarParecidos(); if (!k) return aviso(T`No hay procesos con títulos parecidos`); apilar(f); guardar(); dibujar(); aviso(T`Se unieron ${k} procesos. Podés deshacerlo.`); };
  $("#nuevoProc").onclick = () => cambiar(() => { const p = { id: uid(), incluir: true, titulo: "", objetivo: "", donde: "", verificacion: "", notas: [], pasos: [] }; ps.splice(ps.findIndex((x) => x.id === E.sel) + 1, 0, p); E.sel = p.id; });
  const casillas = $$(".lista li input", el);
  $("#todos").onchange = (e) => { E.marcados = new Set(e.target.checked ? ps.map((p) => p.id) : []); casillas.forEach((x) => (x.checked = e.target.checked)); botones(); };
  let arrastra = null, ultimo = null;
  $$(".lista li", el).forEach((li, i) => {
    const id = li.dataset.id;
    casillas[i].onclick = (e) => { // con Mayús marca todo el rango
      const [a, b] = e.shiftKey && ultimo !== null ? [Math.min(i, ultimo), Math.max(i, ultimo)] : [i, i], si = e.target.checked;
      for (let j = a; j <= b; j++) { E.marcados[si ? "add" : "delete"](ps[j].id); casillas[j].checked = si; }
      ultimo = i; botones();
    };
    $(".ir", li).onclick = () => { E.sel = id; dibujar(); $(`.lista li[data-id="${id}"] .ir`)?.focus({ preventScroll: true }); if (innerWidth < 1150) $("#ficha").scrollIntoView(); };
    $(".ir", li).onkeydown = (e) => { if (e.altKey && ["ArrowUp", "ArrowDown"].includes(e.key)) { e.preventDefault(); const i = ps.findIndex((p) => p.id === id), j = i + (e.key === "ArrowUp" ? -1 : 1); if (ps[j]) { cambiar(() => mover(ps, i, j)); $(`.lista li[data-id="${id}"] .ir`)?.focus(); } } };
    li.ondragstart = (e) => { arrastra = id; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", ""); };
    li.ondragover = (e) => { if (arrastra && arrastra !== id) { e.preventDefault(); li.classList.add("arriba"); } };
    li.ondragleave = () => li.classList.remove("arriba");
    li.ondragend = () => (arrastra = null);
    li.ondrop = (e) => { if (!arrastra) return; e.preventDefault(); const de = ps.findIndex((p) => p.id === arrastra), a = ps.findIndex((p) => p.id === id); arrastra = null; cambiar(() => mover(ps, de, de < a ? a - 1 : a)); };
  });
  escribir($(".barra-ed .campo", el), () => E.ed, "titulo");
  marcarGuardado(); pintarProblemas();
}
const mover = (l, de, a) => l.splice(a, 0, ...l.splice(de, 1));

/** Une un campo de texto con el borrador. La primera letra de cada edición deja un punto para Deshacer. */
function escribir(lab, obj, clave) {
  const i = $("input,textarea", lab); let antes = null;
  i.onfocus = () => (antes = foto());
  i.oninput = () => { if (antes) { apilar(antes); antes = null; } obj()[clave] = i.value; guardar(); };
}

const VACIAS = new Set("de del la las el los en y a con para por mediante un una desde al su sobre the of to and in for with an on from by using".split(" "));
const raices = (t) => new Set(t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").split(/[^a-z0-9]+/).filter((w) => w && !VACIAS.has(w)).map((w) => w.slice(0, 6)));
function parecido(a, b) { const x = raices(a), y = raices(b); if (!x.size || !y.size) return 0; let n = 0; x.forEach((w) => (n += y.has(w))); return n / (x.size + y.size - n); }
/** El primero se queda con los pasos de todos. Los repetidos no se borran: quedan afuera. */
function unir(m) {
  const [p, ...resto] = m;
  for (const o of resto) {
    p.pasos.push(...o.pasos); p.notas.push(...o.notas);
    for (const c of ["objetivo", "donde", "verificacion"]) p[c] ||= o[c];
  }
  p.incluir = m.some((x) => x.incluir);
  const vistos = [];
  for (const s of p.pasos) { if (!s.incluir) continue; if (vistos.some((v) => parecido(v.accion, s.accion) >= 0.75)) s.incluir = false; else vistos.push(s); }
  E.ed.procesos = E.ed.procesos.filter((x) => !resto.includes(x));
}
function juntarParecidos() {
  const grupos = [];
  for (const p of dentro()) { const g = grupos.find((g) => parecido(g[0].titulo, p.titulo) >= 0.6); g ? g.push(p) : grupos.push([p]); }
  const m = grupos.filter((g) => g.length > 1); m.forEach(unir);
  return m.reduce((n, g) => n + g.length, 0);
}

function fichaProceso(el) {
  const ps = E.ed.procesos, p = ps.find((x) => x.id === E.sel);
  if (!p) { el.innerHTML = `<div class="vacio"><h2>${T`No hay procesos`}</h2><p>${T`Creá uno con «Nuevo».`}</p></div>`; return; }
  let n = 0;
  el.innerHTML = `${p.incluir ? "" : `<div class="chequeo mal"><b>${T`Este proceso está afuera del manual`}</b><button class="enlace" id="incluirProc">${T`Volver a incluirlo`}</button></div>`}
    ${campo("titulo", p.titulo, { clase: "titulo-proc", max: 180 })}
    <div class="dos">${campo("objetivo", p.objetivo, { largo: true })}${campo("donde", p.donde, { largo: true, max: 300 })}</div>
    <h3>${T`Pasos`}</h3>
    ${p.pasos.map((s, i) => `<section class="paso ${s.incluir ? "" : "fuera"}" data-paso="${s.id}"><b>${s.incluir ? ++n : ""}</b>
      <div>${s.cuadro && !s.sin_captura ? `<button class="mini" data-acc="ver" title="${T`Ver en grande`}"><img loading="lazy" src="${esc(urlMini(s.video, s.cuadro))}" alt="${T`Captura del minuto ${minuto(s.cuadro)}`}"><span>${T`Video ${s.video.slice(1)}, ${minuto(s.cuadro)}`}</span></button>` : `<button class="mini" data-acc="cambiar">${T`Sin captura. Elegir una`}</button>`}
        <div class="enlaces">${s.cuadro && !s.sin_captura ? `<button class="enlace" data-acc="cambiar">${T`Cambiar`}</button><button class="enlace" data-acc="quitar">${T`Quitar`}</button>` : s.cuadro ? `<button class="enlace" data-acc="volver">${T`Volver a ponerla`}</button>` : ""}</div></div>
      <div>${campo("accion", s.accion, { largo: true, max: 1800 })}${s.cuadro && !s.sin_captura ? campo("epigrafe", s.epigrafe, { max: 500 }) : ""}
        <div class="enlaces"><button class="enlace" data-acc="subir" ${i ? "" : "disabled"}>${T`Subir`}</button><button class="enlace" data-acc="bajar" ${i < p.pasos.length - 1 ? "" : "disabled"}>${T`Bajar`}</button>
          <button class="enlace" data-acc="sacar">${s.incluir ? T`Sacar del manual` : T`Volver a incluir`}</button>${i ? `<button class="enlace" data-acc="partir">${T`Separar desde acá`}</button>` : ""}
          ${ps.length > 1 ? `<select aria-label="${T`Mover a otro proceso`}"><option value="">${T`Mover a…`}</option>${ps.filter((x) => x !== p).map((x) => `<option value="${x.id}">${esc(x.titulo || T`Sin título`)}</option>`).join("")}</select>` : ""}</div></div></section>`).join("") || `<p class="cargando" style="padding:0 0 14px" data-campo="pasos">${T`Todavía no tiene pasos.`}</p>`}
    <div class="agregar"><button class="btn" id="desdeVideo">${T`Agregar pasos desde el video`}</button><button class="btn" id="pasoTexto">${T`Agregar un paso sin captura`}</button></div>
    ${campo("verificacion", p.verificacion, { largo: true })}
    <h3>${T`Recuadros`}</h3>
    ${p.notas.map((x, i) => `<div class="nota" data-nota="${i}"><select aria-label="${T`Tipo de recuadro`}">${Object.entries(NOTAS).map(([k, v]) => `<option value="${k}" ${k === x.tipo ? "selected" : ""}>${v}</option>`).join("")}</select>${campo("nota", x.texto, { largo: true, max: 1800 })}<button class="enlace">${T`Quitar`}</button></div>`).join("")}
    <button class="btn chico" id="nuevaNota">${T`Agregar un recuadro`}</button>`;

  if ($("#incluirProc")) $("#incluirProc").onclick = () => cambiar(() => (p.incluir = true));
  for (const c of ["titulo", "objetivo", "donde", "verificacion"]) escribir($(`:scope > [data-campo=${c}], .dos > [data-campo=${c}]`, el), () => E.ed.procesos.find((x) => x.id === p.id), c);
  $(".titulo-proc input", el).addEventListener("input", (e) => { const t = $(".lista li.sel .ir span"); if (t) t.textContent = t.textContent.replace(/^(\d+\. )?.*$/s, (_, a) => (a || "") + (e.target.value || T`Sin título`)); });
  $("#desdeVideo").onclick = () => elegir({ varios: true, listo: (xs) => cambiar(() => p.pasos.push(...xs.map((x) => ({ id: uid(), incluir: true, video: x.video, cuadro: x.n, sin_captura: false, accion: x.texto.slice(0, 1800), epigrafe: "" })))) });
  $("#pasoTexto").onclick = () => { cambiar(() => p.pasos.push({ id: uid(), incluir: true, video: null, cuadro: null, sin_captura: false, accion: "", epigrafe: "" })); $$(".paso textarea").at(-1)?.focus(); };
  $("#nuevaNota").onclick = () => { cambiar(() => p.notas.push({ tipo: "aclaracion", texto: "" })); $$(".nota textarea").at(-1)?.focus(); };
  $$(".nota", el).forEach((d) => {
    const i = +d.dataset.nota;
    escribir($(".campo", d), () => E.ed.procesos.find((x) => x.id === p.id).notas[i], "texto");
    $("select", d).onchange = (e) => cambiar(() => (p.notas[i].tipo = e.target.value));
    $(".enlace", d).onclick = () => cambiar(() => p.notas.splice(i, 1));
  });
  $$(".paso", el).forEach((d) => {
    const i = p.pasos.findIndex((s) => s.id === d.dataset.paso), s = p.pasos[i];
    $$(".campo", d).forEach((c) => escribir(c, () => E.ed.procesos.find((x) => x.id === p.id).pasos.find((x) => x.id === s.id), c.dataset.campo));
    const sel = $("select", d); if (sel) sel.onchange = () => { const o = ps.find((x) => x.id === sel.value); if (o) cambiar(() => o.pasos.push(...p.pasos.splice(i, 1)), T`El paso pasó a «${o.titulo}»`); };
    $$("[data-acc]", d).forEach((b) => (b.onclick = () => ({
      ver: () => lupa([{ src: "/f/trabajo/" + encodeURIComponent(S.tema) + `/${s.video}/frames/f_${String(s.cuadro).padStart(5, "0")}.jpg`, txt: T`Imagen original, sin tapar. Los datos se tapan en el paso siguiente.` }], 0),
      cambiar: () => elegir({ video: s.video, listo: ([x]) => cambiar(() => Object.assign(s, { video: x.video, cuadro: x.n, sin_captura: false })) }),
      quitar: () => cambiar(() => (s.sin_captura = true)), volver: () => cambiar(() => (s.sin_captura = false)),
      subir: () => cambiar(() => mover(p.pasos, i, i - 1)), bajar: () => cambiar(() => mover(p.pasos, i, i + 1)),
      sacar: () => cambiar(() => (s.incluir = !s.incluir)),
      partir: () => cambiar(() => { const o = { ...p, id: uid(), titulo: p.titulo ? (p.titulo + (E.ed.idioma === "en" ? " (continued)" : " (continuación)")).slice(0, 180) : "", verificacion: p.verificacion, notas: [], pasos: p.pasos.splice(i) }; p.verificacion = ""; ps.splice(ps.indexOf(p) + 1, 0, o); }, T`Se separó en dos procesos`),
    })[b.dataset.acc]()));
  });
}

function pintarProblemas() {
  if (S.vista !== "revisar" || !E.ed || !$("#ficha")) return;
  const con = new Set(E.prob.map((x) => x.proceso));
  $$(".lista li").forEach((li) => ($(".punto", li).hidden = !con.has(li.dataset.id)));
  $$(".campo.mal").forEach((c) => { c.classList.remove("mal"); $("em", c).textContent = ""; });
  for (const x of E.prob) {
    if (x.proceso && x.proceso !== E.sel) continue;
    const c = !x.proceso ? $("[data-campo=titulo_manual]") : x.paso ? $(`.paso[data-paso="${x.paso}"] [data-campo=${x.campo}]`)
      : x.campo === "nota" ? $$(".nota .campo").find((c) => x.tipo === "vacio" ? !$("textarea", c).value.trim() : $("textarea", c).value.includes(x.palabra)) : $(`#ficha [data-campo=${x.campo}]`);
    if (c?.classList.contains("campo")) { c.classList.add("mal"); $("em", c).textContent = textoProblema(x); }
  }
  const b = $("#siguienteProb"); b.hidden = !E.prob.length; b.textContent = T`Ver lo que falta corregir (${E.prob.length})`;
  b.onclick = () => {
    const x = E.prob[(pintarProblemas.i = ((pintarProblemas.i ?? -1) + 1) % E.prob.length)];
    if (x.proceso && x.proceso !== E.sel) { E.sel = x.proceso; dibujar(); }
    const c = x.paso ? $(`.paso[data-paso="${x.paso}"] .mal`) : $("#ficha .mal") || $(".mal") || $("#desdeVideo");
    c?.scrollIntoView({ block: "center" }); ($("input,textarea", c || document) || c)?.focus({ preventScroll: true });
    if (x.tipo === "sin_pasos") aviso(T`Este proceso no tiene pasos: agregale alguno o sacalo del manual.`);
  };
}

// Elegir capturas de los videos
const elegir = intentar(async ({ varios = false, video, listo }) => {
  const l = listos(), dlg = $("#elegir"), sel = new Map(); let items = [];
  if (!l.length) throw Error(T`No hay videos preparados.`);
  $("#eTitulo").textContent = varios ? T`Elegir capturas` : T`Elegir la captura`;
  $("#eVideo").innerHTML = l.map((v) => `<option value="${v.id}" ${v.id === (video || elegir.ultimo) ? "selected" : ""}>${T`Video ${v.n}`}</option>`).join(""); $("#eBuscar").value = "";
  const pintar = () => {
    const b = $("#eBuscar").value.trim().toLowerCase(), vid = $("#eVideo").value;
    $("#rejilla").innerHTML = items.filter((x) => !b || x.texto.toLowerCase().includes(b)).map((x) => `<button data-n="${x.n}" aria-pressed="${sel.has(vid + "/" + x.n)}"><img loading="lazy" src="${esc(urlMini(vid, x.n))}" alt=""><small><b>${x.tiempo}</b> ${esc(x.texto)}</small></button>`).join("") || "<p>${T`No hay momentos con ese texto.`}</p>";
    $("#eOk").textContent = varios ? (sel.size ? T`Agregar ${cant(sel.size, T`paso`, T`pasos`)}` : T`Agregar`) : T`Usar esta captura`; $("#eOk").disabled = !sel.size;
  };
  const cargar = intentar(async () => { const v = (elegir.ultimo = $("#eVideo").value); $("#rejilla").innerHTML = "<p>${T`Cargando…`}</p>"; const r = (await api("/api/momentos?" + q({ v }))).items; if ($("#eVideo").value === v) { items = r; pintar(); } });
  $("#eVideo").onchange = cargar; $("#eBuscar").oninput = pintar;
  $("#rejilla").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    const v = $("#eVideo").value, k = v + "/" + b.dataset.n, ya = sel.has(k);
    if (!varios) sel.clear();
    ya ? sel.delete(k) : sel.set(k, { video: v, ...items.find((x) => x.n === +b.dataset.n) });
    $$("#rejilla button").forEach((x) => x.setAttribute("aria-pressed", sel.has(v + "/" + x.dataset.n)));
    $("#eOk").disabled = !sel.size; if (varios) $("#eOk").textContent = sel.size ? T`Agregar ${cant(sel.size, T`paso`, T`pasos`)}` : T`Agregar`;
  };
  $("#eCancelar").onclick = () => dlg.close();
  $("#eOk").onclick = () => { dlg.close(); listo([...sel.values()].sort((a, b) => a.video.localeCompare(b.video, "es", { numeric: true }) || a.n - b.n)); };
  $("#rejilla").innerHTML = ""; dlg.showModal(); await cargar();
});

// ---------- 3. Tapar ----------
const HERR = { tapar: [T`Tapar`, "t", T`Arrastrá sobre lo que haya que tapar: queda en negro.`], recuadros: [T`Marcar en rojo`, "m", T`Arrastrá sobre el botón o el dato que querés señalar.`], recorte: [T`Recortar`, "r", T`Arrastrá sobre la parte de la captura que va en el manual.`] };
const srcCap = (k) => { const [v, n] = k.split("/"); return "/api/captura?" + q({ v, n }); };

function vistaTapar(el) {
  if (!E.ed) return sinBorrador(el);
  const ks = claves();
  if (!ks.length) { el.innerHTML = `<div class="vacio"><h2>${T`El borrador no tiene capturas`}</h2><p>${T`Agregá pasos desde el video en Revisar, o seguí si el manual va sin imágenes.`}</p><button class="btn prim" id="aDesc">${T`Seguir: descargar`}</button></div>`; $("#aDesc").onclick = () => irA("descargar"); return; }
  if (!ks.includes(E.cap)) E.cap = ks.find((k) => !E.ed.capturas[k]?.lista) || ks[0];
  const k = E.cap, i = ks.indexOf(k), c = cap(k), [v] = k.split("/"), faltan = ks.filter((x) => !E.ed.capturas[x]?.lista);
  const paso = dentro().flatMap((p) => p.pasos.filter(conCaptura).map((s) => [p, s])).find(([, s]) => `${s.video}/${s.cuadro}` === k);
  const otras = faltan.filter((x) => x !== k && x.startsWith(v + "/")), arriba = $(".miniaturas", el)?.scrollTop || 0;
  el.innerHTML = `<div class="tapar"><div>
      <div class="herr-tapar"><div class="grupo" role="group" aria-label="${T`Herramienta`}">${Object.entries(HERR).map(([h, [n, cl]]) => `<button data-h="${h}" aria-pressed="${E.herr === h}"><i class="muestra ${cl}"></i>${n}</button>`).join("")}</div>
        <button class="btn chico" id="zNueva" title="${T`También sirve sin mouse: después movela con las flechas`}">${T`Agregar zona`}</button><button class="btn chico" id="zBorrar" disabled>${T`Borrar zona`}</button><button class="btn chico" id="deshacer" ${E.deshacer.length ? "" : "disabled"}>${T`Deshacer`}</button>
        <span class="guardado" id="guardado" style="padding:0" aria-live="polite"></span></div>
      <div class="lienzo cargando-img" id="lienzo"><img alt="${T`Captura ${i + 1}: ${esc(paso[1].accion)}`}"><svg tabindex="0" aria-label="${T`Zonas de la captura`}"></svg></div>
      <div class="pie-tapar"><button class="btn" id="ant" aria-label="${T`Captura anterior`}">‹</button><button class="btn" id="sig" aria-label="${T`Captura siguiente`}">›</button>
        <p><b>${T`Captura ${i + 1} de ${ks.length}.`}</b> ${esc(paso[0].titulo)}: ${esc(paso[1].accion.slice(0, 160))}<br><span id="consejo">${HERR[E.herr][2]}</span></p>
        <button class="btn prim" id="aprobar" disabled>${c.lista ? T`Volver a revisar` : faltan.length > 1 ? T`Está bien, siguiente` : T`Está bien`}</button></div>
      <div class="enlaces" style="margin-top:8px"><button class="enlace" id="repetir" ${c.tapar.length && otras.length ? "" : "disabled"}>${otras.length === 1 ? T`Tapar lo mismo en la que falta del video ${v.slice(1)}` : T`Tapar lo mismo en las ${otras.length} que faltan del video ${v.slice(1)}`}</button><button class="enlace" id="sinCap">${T`Sacar esta captura del manual`}</button></div>
      ${faltan.length ? "" : `<div class="chequeo bien" style="margin-top:18px"><b>${T`Miraste todas las capturas`}</b>${T`Ya podés generar el DOCX y el PDF.`} <button class="enlace" id="aDesc">${T`Seguir: descargar`}</button></div>`}
    </div>
    <aside class="miniaturas"><h3>${T`${ks.length - faltan.length} de ${ks.length} miradas`}</h3>${ks.map((x, j) => { const [a, b] = x.split("/"); return `<button data-k="${x}" aria-label="${T`Captura ${j + 1}`}${E.ed.capturas[x]?.lista ? T`, mirada` : ""}" aria-current="${x === k}" class="${E.ed.capturas[x]?.lista ? "lista-ok" : ""}"><img loading="lazy" src="${esc(urlMini(a, +b))}" alt=""></button>`; }).join("")}</aside></div>`;
  const min = $(".miniaturas", el), act = $("[aria-current=true]", min); min.scrollTop = arriba;
  if (act.offsetTop < min.scrollTop || act.offsetTop + act.offsetHeight > min.scrollTop + min.clientHeight) min.scrollTop = act.offsetTop - min.clientHeight / 2;
  const ir = (x) => { E.cap = x; E.zona = null; dibujar(); };
  $$("[data-k]", el).forEach((b) => (b.onclick = () => ir(b.dataset.k)));
  $("#ant").onclick = () => ir(ks[(i - 1 + ks.length) % ks.length]); $("#sig").onclick = () => ir(ks[(i + 1) % ks.length]);
  $("#aprobar").onclick = () => { c.lista = !c.lista; guardar(); if (c.lista) { const o = [...ks.slice(i + 1), ...ks.slice(0, i)].find((x) => !E.ed.capturas[x]?.lista); if (o) return ir(o); } dibujar(); };
  $("#repetir").onclick = () => cambiar(() => otras.forEach((x) => { const o = cap(x); for (const z of c.tapar) if (!o.tapar.some((y) => y.join() === z.join())) o.tapar.push([...z]); }), T`Zonas copiadas a ${cant(otras.length, T`captura`, T`capturas`)}. Igual hay que mirarlas.`);
  $("#sinCap").onclick = () => cambiar(() => E.ed.procesos.forEach((p) => p.pasos.forEach((s) => { if (`${s.video}/${s.cuadro}` === k) s.sin_captura = true; })), T`El paso queda sin captura`);
  $("#deshacer").onclick = deshacer; if ($("#aDesc")) $("#aDesc").onclick = () => irA("descargar");
  const usar = (h) => { E.herr = h; $$("[data-h]", el).forEach((b) => b.setAttribute("aria-pressed", b.dataset.h === h)); $("#consejo").textContent = HERR[h][2]; };
  $$("[data-h]", el).forEach((b) => (b.onclick = () => usar(b.dataset.h)));
  marcarGuardado();

  const img = $("#lienzo img"), svg = $("#lienzo svg");
  img.onload = () => { if (!img.isConnected) return; $("#lienzo").classList.remove("cargando-img"); $("#aprobar").disabled = false; lienzo(svg, img, c); const o = ks[i + 1]; if (o) new Image().src = srcCap(o); };
  img.onerror = () => { if (!img.isConnected) return; $("#lienzo").classList.remove("cargando-img"); aviso(T`No se pudo abrir esta captura. Volvé a preparar el video.`, true); };
  img.src = srcCap(k);
}

function lienzo(svg, img, c) {
  const W = img.naturalWidth, H = img.naturalHeight, lim = (v, m) => Math.max(0, Math.min(m, Math.round(v)));
  const zona = () => E.zona && (E.zona.t === "recorte" ? c.recorte : c[E.zona.t][E.zona.i]);
  const poner = (t, r) => { if (t === "recorte") { c.recorte = r; E.zona = { t, i: 0 }; } else { c[t].push(r); E.zona = { t, i: c[t].length - 1 }; } };
  const orden = ([a, b, x, y]) => [Math.min(a, x), Math.min(b, y), Math.max(a, x), Math.max(b, y)];
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const pintar = () => {
    const r = ([x, y, X, Y], at) => `<rect x="${x}" y="${y}" width="${X - x}" height="${Y - y}" ${at}/>`, z = zona();
    svg.innerHTML = c.tapar.map((b, i) => r(b, `class="zona" data-t="tapar" data-i="${i}" fill="#000"`)).join("")
      + c.recuadros.map((b, i) => r(b, `class="zona" data-t="recuadros" data-i="${i}" fill="transparent" stroke="#DC1E1E" stroke-width="3"`)).join("")
      + (c.recorte ? `<path d="M0 0H${W}V${H}H0Z M${c.recorte[0]} ${c.recorte[1]}V${c.recorte[3]}H${c.recorte[2]}V${c.recorte[1]}Z" fill="rgba(30,43,58,.72)" pointer-events="none"/>` + r(c.recorte, `class="zona" data-t="recorte" data-i="0" fill="none" pointer-events="stroke" stroke="#fff" stroke-width="3" stroke-dasharray="8 6"`) : "")
      + (z ? r(z, `fill="none" stroke="#4FA3E0" stroke-width="2" pointer-events="none"`) + `<rect class="asa" x="${z[2] - 7}" y="${z[3] - 7}" width="14" height="14" stroke-width="2"/>` : "");
    const b = $("#zBorrar"); if (b) b.disabled = !z;
  };
  const punto = (e) => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()); return [lim(p.x, W), lim(p.y, H)]; };
  const corrida = (r, dx, dy) => { const x = lim(r[0] + dx, W - (r[2] - r[0])), y = lim(r[1] + dy, H - (r[3] - r[1])); return [x, y, x + r[2] - r[0], y + r[3] - r[1]]; };
  const fijar = (r) => { const z = zona(); if (z) r.forEach((v, i) => (z[i] = v)); };
  const terminar = (f) => { if (f !== foto()) { apilar(f); guardar(); $("#repetir") && ($("#repetir").disabled = !c.tapar.length); } pintar(); };
  svg.onpointerdown = (e) => {
    if (e.button) return; e.preventDefault(); svg.focus({ preventScroll: true }); svg.setPointerCapture(e.pointerId);
    const f = foto(), [x0, y0] = punto(e), sobre = e.target.dataset, asa = e.target.classList.contains("asa"); let modo = "nueva", base;
    if (asa) { modo = "tamano"; base = [...zona()]; }
    else if (sobre?.t) { E.zona = { t: sobre.t, i: +sobre.i }; modo = "mover"; base = [...zona()]; }
    else E.zona = null;
    const previo = c.recorte && [...c.recorte];
    svg.onpointermove = (m) => {
      const [x, y] = punto(m);
      if (modo === "mover") fijar(corrida(base, x - x0, y - y0));
      else if (modo === "tamano") fijar([base[0], base[1], Math.max(base[0] + 4, x), Math.max(base[1] + 4, y)]);
      else { const r = orden([x0, y0, x, y]); if (!E.zona) { if (r[2] - r[0] < 4 || r[3] - r[1] < 4) return; poner(E.herr, r); } else if (r[2] > r[0] && r[3] > r[1]) fijar(r); }
      pintar();
    };
    svg.onpointerup = () => { svg.onpointermove = svg.onpointerup = svg.onpointercancel = null; terminar(f); };
    svg.onpointercancel = () => { if (previo) c.recorte = previo; svg.onpointerup(); };
    pintar();
  };
  const borrar = () => { if (!zona()) return; const f = foto(); if (E.zona.t === "recorte") c.recorte = null; else c[E.zona.t].splice(E.zona.i, 1); E.zona = null; terminar(f); };
  $("#zBorrar").onclick = borrar;
  $("#zNueva").onclick = () => { const f = foto(); poner(E.herr, [W * .4, H * .45, W * .6, H * .55].map(Math.round)); terminar(f); svg.focus(); };
  svg.onkeydown = (e) => {
    if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); return borrar(); }
    if (e.key === "Escape") { E.zona = null; return pintar(); }
    if (e.key === "Enter") { e.preventDefault(); return $("#aprobar").click(); }
    const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], z = zona();
    if (!d) return; e.preventDefault();
    if (!z) return d[0] && $(d[0] > 0 ? "#sig" : "#ant").click();
    const f = foto(), k = 6;
    fijar(e.shiftKey ? [z[0], z[1], Math.max(z[0] + 4, lim(z[2] + d[0] * k, W)), Math.max(z[1] + 4, lim(z[3] + d[1] * k, H))] : corrida(z, d[0] * k, d[1] * k)); terminar(f);
  };
  pintar(); svg.focus({ preventScroll: true });
}

// ---------- 4. Descargar ----------
function vistaDescargar(el, d) {
  const ks = E.ed ? claves().length : 0, v = E.ed ? vistas() : 0, docs = d.documentos || [], listo = E.ed && !E.prob.length && dentro().length && v === ks;
  const req = (ok, txt, vista, btn) => `<li class="${ok ? "ok" : ""}"><i>${ok ? "✓" : "!"}</i><span>${txt}</span>${ok ? "" : `<button class="btn chico" data-ir="${vista}">${btn}</button>`}</li>`;
  const borrador = E.ed ? `<div class="bloque"><h2>${docs.length ? T`Volver a generar` : T`Generar el DOCX y el PDF`}</h2><p>${T`Se arma con lo que quedó en Revisar y en Tapar datos. Cada vez se crea un documento nuevo; los anteriores se conservan.`}</p>
    <ul class="requisitos">${req(!E.prob.length && dentro().length, E.prob.length ? cant(E.prob.length, T`texto por corregir`, T`textos por corregir`) : dentro().length ? `${cant(dentro().length, T`proceso revisado`, T`procesos revisados`)}` : T`No hay procesos incluidos`, "revisar", T`Corregir`)}
      ${req(v === ks, v === ks ? (ks ? `${cant(ks, T`captura mirada`, T`capturas miradas`)}` : T`Sin capturas`) : T`Faltan mirar ${ks - v} de ${ks} capturas`, "tapar", T`Mirarlas`)}</ul>
    <button class="btn prim" id="generar" ${listo ? "" : "disabled"}>${T`Generar DOCX y PDF`}</button></div>` : "";
  const deBorrador = docs.length ? `<div class="bloque"><h2>${esc(docs[0].titulo)}</h2><p>${T`Generado el ${docs[0].fecha}. Dale una última leída antes de entregarlo.`}${docs[0].hueco > 20 ? T` Hay una página con ${docs[0].hueco} % libre al pie.` : ""}</p>
    <div class="video-acc" style="margin:0 0 20px"><button class="btn prim" data-doc="docx">${T`Abrir el DOCX`}</button><button class="btn" data-doc="pdf">${T`Abrir el PDF`}</button><button class="btn" data-doc="carpeta">${T`Abrir la carpeta`}</button></div>
    <div class="paginas">${docs[0].paginas.map((p, i) => `<button class="pagina" data-pb="${i}"><img loading="lazy" src="/api/pagina?${esc(q({ d: docs[0].nombre, p }))}" alt="${T`Página ${i + 1}`}"><small>${T`Página ${i + 1}`}</small></button>`).join("")}</div>
    ${docs.length > 1 ? `<details class="mas"><summary>${cant(docs.length - 1, T`versión anterior`, T`versiones anteriores`)}</summary>${docs.slice(1).map((x) => `<div class="fila-mas"><span>${x.fecha}</span><button class="enlace" data-viejo="${x.nombre}">${T`Abrir la carpeta`}</button></div>`).join("")}</details>` : ""}</div>` : "";
  el.innerHTML = deBorrador + borrador
    || `<div class="vacio"><h2>${T`Todavía no hay nada para descargar`}</h2><p>${T`Prepará un video, revisá el borrador y mirá las capturas. El DOCX y el PDF se generan acá.`}</p><button class="btn prim" data-ir="videos">${T`Ir a Videos`}</button></div>`;
  $$("[data-ir]", el).forEach((b) => (b.onclick = () => irA(b.dataset.ir)));
  if ($("#generar")) $("#generar").onclick = intentar(async () => { await enviarGuardado(); if (E.error) throw Error(T`No se pudo guardar el borrador: ` + E.error); await tarea("/api/generar", {}); });
  const doc = (nombre, que) => intentar(() => api("/api/abrir_documento", { tema: S.tema, nombre, que }))();
  $$("[data-doc]", el).forEach((b) => (b.onclick = () => doc(docs[0].nombre, b.dataset.doc)));
  $$("[data-viejo]", el).forEach((b) => (b.onclick = () => doc(b.dataset.viejo, "carpeta")));
  $$("[data-pb]", el).forEach((b) => (b.onclick = () => lupa(docs[0].paginas.map((p, i) => ({ src: "/api/pagina?" + q({ d: docs[0].nombre, p }), txt: T`Página ${i + 1} de ${docs[0].paginas.length}` })), +b.dataset.pb)));
}
// ---------- pendientes ----------
function vistaPendientes(el) {
  const b = E.ed?.pendientes || [];
  el.innerHTML = b.length ? `<div class="barra"><span>${T`La IA anotó esto al armar el borrador: falló o quedó a medias, y no entra al manual.`}</span></div><div class="pendientes"><ul>${b.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>`
    : `<div class="vacio"><h2>${T`No hay pendientes`}</h2><p>${T`Acá queda lo que falló o quedó a medias en un video. No entra al manual hasta que se vea funcionando.`}</p></div>`;
}

// ---------- ayuda ----------
function vistaAyuda(el, d) {
  const ir = (v, t) => (d ? `<button class="btn chico" data-ir="${v}">${t}</button>` : "");
  el.innerHTML = `<div class="ayuda">
    <h2>${T`De una grabación a un manual en DOCX y PDF`}</h2>
    <p>${T`Elegí o creá un tema a la izquierda: cada tema es un manual. Después seguí los cuatro pasos de arriba. Todo se hace en esta PC y nada se sube a internet.`}</p>
    <ol class="guia">
      <li><h3>${T`Videos`}</h3><p>${T`Arrastrá una o varias grabaciones, con audio en español o en inglés. Se transcriben y se separan los momentos en que cambia la pantalla. Marcá las que van en el manual y tocá «Armar el borrador». La IA puede tardar más de una hora con videos largos; podés cancelar y seguir después, porque lo analizado se guarda.`}</p>${ir("videos", T`Ir a Videos`)}</li>
      <li><h3>${T`Revisar`}</h3><p>${T`El borrador sale con repetidos. Empezá con «Juntar parecidos». Después marcá los que quieras unir o sacar, arrastralos para ordenarlos y corregí los textos. Lo que sacás no se borra: se puede volver a incluir. Se guarda solo.`}</p>${ir("revisar", T`Ir a Revisar`)}</li>
      <li><h3>${T`Tapar datos`}</h3><p>${T`El panel tapa los nombres que reconoce, pero no los ve todos. Mirá cada captura y arrastrá el mouse sobre lo que falte tapar. También podés marcar en rojo un botón o recortar la imagen. «Está bien, siguiente» pasa a la próxima.`}</p>${ir("tapar", T`Ir a Tapar datos`)}</li>
      <li><h3>${T`Descargar`}</h3><p>${T`Cuando no quedan textos por corregir ni capturas sin mirar, se habilita «Generar DOCX y PDF».`}</p>${ir("descargar", T`Ir a Descargar`)}</li>
    </ol>
    <h2>${T`Antes de compartir`}</h2>
    <div class="ojo"><ul>
      <li>${T`Entregá solo el DOCX o el PDF, después de leerlo completo.`}</li>
      <li>${T`No compartas la carpeta <b>trabajo</b>, el visor de cuadros ni las grabaciones: tienen nombres reales y pueden tener claves.`}</li>
      <li>${T`<b>patrones_sensibles.txt</b> también tiene nombres reales, porque es la lista de lo que hay que tapar.`}</li>
    </ul></div>
    <h2>${T`Idioma y modo oscuro`}</h2>
    <p>${T`Se cambian abajo a la izquierda y quedan guardados en este navegador. El idioma de cada manual es aparte: se elige en Videos, al lado de «Armar el borrador».`}</p>
    <h2>${T`Teclas para ir más rápido`}</h2>
    <p>${T`En Tapar datos: <b>Enter</b> aprueba y pasa a la siguiente, <b>← →</b> cambian de captura y <b>Supr</b> borra la zona elegida. Con una zona elegida, las flechas la mueven y con <b>Mayús</b> cambian su tamaño. En la lista de procesos, <b>Alt + ↑ ↓</b> cambia el orden.`}</p>
    <h2>${T`Si algo no sale`}</h2>
    <details><summary>${T`Un texto queda en rojo y no me deja generar`}</summary><p>${T`Está vacío o tiene una palabra que suele acompañar un dato, como «clave», «usuario» o «cuenta», una IP o un nombre de la lista. Escribilo de otra forma: por ejemplo, «credenciales» en lugar de «clave».`}</p></details>
    <details><summary>${T`Falla al generar el manual`}</summary><p>${T`Fijate que LibreOffice esté instalado y que el documento no esté abierto, y probá otra vez.`}</p></details>
    <details><summary>${T`Edité el DOCX a mano y quiero generarlo de nuevo`}</summary><p>${T`Cada vez se crea un documento nuevo a partir de Revisar. Lo que tocaste a mano queda en el anterior y no pasa al nuevo.`}</p></details>
    <details><summary>${T`El panel dejó de responder`}</summary><p>${T`Se apaga solo unos dos minutos después de cerrar la pestaña. Abrilo de nuevo con doble clic en Panel.`}</p></details>
    <details><summary>${T`No aparecen los cuadros de un video`}</summary><p>${T`Se pueden haber borrado para liberar espacio. Volvé a arrastrar la grabación original.`}</p></details>
  </div>`;
  $$("[data-ir]", el).forEach((b) => (b.onclick = () => irA(b.dataset.ir)));
}

// ---------- lupa ----------
let L = { items: [], i: 0 };
function lupa(items, i) { L = { items, i, foco: document.activeElement }; mostrarLupa(); $("#lupa").classList.add("ver"); $("#lCerrar").focus(); }
function mostrarLupa() { const x = L.items[L.i]; $("#lImg").src = x.src; $("#lTxt").textContent = x.txt; $("#lAnt").hidden = $("#lSig").hidden = L.items.length < 2; }
const cerrarLupa = () => { $("#lupa").classList.remove("ver"); L.foco?.focus?.(); };
const moverLupa = (d) => { L.i = (L.i + d + L.items.length) % L.items.length; mostrarLupa(); };
$("#lAnt").onclick = () => moverLupa(-1); $("#lSig").onclick = () => moverLupa(1); $("#lCerrar").onclick = cerrarLupa;
$("#lupa").onclick = (e) => { if (e.target.id === "lupa") cerrarLupa(); };
document.addEventListener("keydown", (e) => {
  if (!$("#lupa").classList.contains("ver")) return;
  if (e.key === "Escape") cerrarLupa();
  if (e.key === "ArrowLeft") moverLupa(-1);
  if (e.key === "ArrowRight") moverLupa(1);
});

// ---------- tareas ----------
const tarea = intentar(async (ruta, cuerpo) => {
  const t = await api(ruta, { tema: S.tema, ...cuerpo });
  S.tarea = t.id; S.vistaTarea = "en curso"; $("#consola").classList.remove("min"); $("#cMin").textContent = T`Minimizar`; pintarTarea(t); seguir();
});
const reloj = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const falta = (s) => s < 90 ? T`falta alrededor de un minuto` : s < 5400 ? T`faltan unos ${Math.round(s / 60)} min` : T`faltan unas ${(Math.round(s / 1800) / 2).toLocaleString(IDIOMA)} horas`;
function pintarTarea(t) {
  const c = $("#consola"), curso = t.estado === "en curso"; c.classList.add("ver");
  $("#cTitulo").textContent = srv(t.titulo) + (t.tema ? ` (${t.tema})` : "");
  $("#cEstado").textContent = { "en curso": t.cancelando ? T`cancelando…` : reloj(t.duracion), lista: T`terminó en ${reloj(t.duracion)}`, "falló": T`falló`, cancelada: T`cancelada` }[t.estado];
  const a = curso && t.avance, dice = curso && ["analizar", "generar"].includes(t.tipo) && t.lineas.at(-1);
  $("#cProg").hidden = !a && !dice; $("#cProg div").hidden = !a; if (dice) $("#cProg p").textContent = srv(dice);
  if (a) { $("#cProg i").style.width = a.hecho / a.total * 100 + "%"; $("#cProg p").textContent = `${T`Parte ${a.hecho + 1} de ${a.total}`}${a.faltan ? `, ${falta(a.faltan)}${/== Video \d+ \((\d+) de (\d+)\)/.test(t.lineas.join("\n")) ? T` de este video` : ""}` : T`. Calculando cuánto falta…`}`; }
  $("#cPasos").innerHTML = t.pasos.map((p) => `<li class="${{ listo: "listo", "en curso": curso ? "en-curso" : "", "falló": "fallo" }[p.estado] || ""}"><i>${p.estado === "listo" ? "✓" : p.estado === "falló" ? "!" : ""}</i>${esc(srv(p.nombre))}</li>`).join("");
  const log = $("#cLog"), abajo = log.scrollTop + log.clientHeight >= log.scrollHeight - 30;
  log.textContent = t.lineas.map(srv).join("\n"); if (abajo) log.scrollTop = log.scrollHeight;
  const r = $("#cRes"), clave = t.id + t.estado + t.cancelando; if (r.dataset.clave === clave) return; r.dataset.clave = clave;
  const boton = (id, txt, fn, prim) => { const b = document.createElement("button"); b.className = "btn" + (prim ? " prim" : ""); b.id = id; b.textContent = txt; b.onclick = fn; r.append(b); };
  const ocultar = () => c.classList.remove("ver"), aTema = async (v) => { ocultar(); if (S.tema !== t.tema) { await enviarGuardado(); S.tema = t.tema; localStorage.setItem("tema", t.tema); await cargarTema(); } irA(v); };
  r.innerHTML = "";
  if (curso) { if (!t.cancelando) boton("cCancelar", T`Cancelar`, intentar(async () => { if (confirm(T`¿Cancelar? Lo que ya está hecho se reusa la próxima vez.`)) await api("/api/cancelar", {}); })); }
  else if (t.estado !== "lista") r.innerHTML = `<span class="error">${esc(srv(t.error))}</span>`;
  else if (t.tipo === "preparar") boton("cSig", T`Ver los videos`, () => aTema("videos"), true);
  else if (t.tipo === "analizar") boton("cSig", T`Revisar el borrador`, () => aTema("revisar"), true);
  else if (t.tipo === "generar") boton("cSig", T`Ver el documento`, () => aTema("descargar"), true);
}
async function seguir() {
  clearTimeout(seguir.t);
  try {
    const ts = await api("/api/tareas"), t = ts.find((x) => x.id === S.tarea) || ts.find((x) => x.estado === "en curso");
    if (!t) return;
    const antes = S.vistaTarea; S.tarea = t.id; S.vistaTarea = t.estado; pintarTarea(t);
    if (antes === "en curso" && t.estado !== "en curso") {
      if (t.tipo === "preparar") S.elegidos = null;
      await enviarGuardado(); await cargarEstado(); await cargarTema(t.tipo === "analizar");
      if (t.estado !== "cancelada") aviso(t.estado === "lista" ? T`${srv(t.titulo)}: listo` : T`${srv(t.titulo)}: falló`, t.estado !== "lista");
    }
    if (t.estado === "en curso") seguir.t = setTimeout(seguir, 1000);
  } catch { seguir.t = setTimeout(seguir, 5000); }
}
$("#cMin").onclick = () => { const c = $("#consola"); c.classList.toggle("min"); $("#cMin").textContent = c.classList.contains("min") ? T`Mostrar` : T`Minimizar`; };
$("#cCerrar").onclick = () => $("#consola").classList.remove("ver");

// ---------- navegación ----------
prepararPagina();
// Cambiar de idioma recarga la página: antes se guarda lo que esté pendiente.
$$("[data-idioma]").forEach((b) => (b.onclick = async () => { if (b.dataset.idioma === IDIOMA) return; await enviarGuardado(); localStorage.setItem("idioma", b.dataset.idioma); location.reload(); }));
$("header.cabeza").onclick = (e) => { const b = e.target.closest("[data-vista]"); if (b) irA(b.dataset.vista); };
$("#temas").onclick = intentar(async (e) => {
  const b = e.target.closest("button[data-tema]"); if (!b || b.dataset.tema === S.tema) return;
  await enviarGuardado(); S.tema = b.dataset.tema; localStorage.setItem("tema", S.tema); await cargarTema();
});
$$("[data-abrir]").forEach((b) => (b.onclick = () => abrir(b.dataset.abrir)));
function nuevoTema() { $("#iTema").value = ""; $("#dlgTema").returnValue = ""; $("#dlgTema").showModal(); }
$("#btnNuevoTema").onclick = nuevoTema;
$("#dlgTema").addEventListener("close", intentar(async () => {
  if ($("#dlgTema").returnValue !== "ok") return;
  await enviarGuardado();
  const r = await api("/api/tema_nuevo", { nombre: $("#iTema").value.trim() });
  S.tema = r.tema; localStorage.setItem("tema", S.tema); S.vista = "videos";
  await cargarEstado(); await cargarTema(); aviso(T`Tema «${r.tema}» creado`);
}));
$("#btnCerrar").onclick = intentar(async () => {
  await enviarGuardado(); await api("/api/cerrar", {}); clearInterval(latido);
  document.body.innerHTML = `<div class="vacio" style="grid-column:1/-1;margin-top:20vh"><h2>${T`El panel se cerró`}</h2><p>${T`Para volver a abrirlo, hacé doble clic en Panel, en la carpeta del proyecto.`}</p></div>`;
});
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && ["revisar", "tapar"].includes(S.vista) && !e.target.closest("input,textarea,dialog")) { e.preventDefault(); deshacer(); }
});
const latido = setInterval(() => api("/api/latido", {}).catch(() => {}), 20000);
addEventListener("beforeunload", (e) => { if (E.pend) { enviarGuardado(); e.preventDefault(); } });
addEventListener("pagehide", () => { fetch("/api/salida", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json", "X-Panel": "1" }, body: "{}" }).catch(() => {}); });
addEventListener("pageshow", (e) => { if (e.persisted) api("/api/latido", {}).catch(() => {}); });
// Al volver a la pestaña se actualizan los videos y el manual, sin tocar lo que se está editando.
document.addEventListener("visibilitychange", () => { if (document.hidden) enviarGuardado(); else if (["videos", "descargar", "pendientes"].includes(S.vista)) intentar(async () => { await cargarEstado(); await cargarTema(false); })(); });

(async () => {
  try {
    api("/api/latido", {}); await cargarEstado();
    const u = new URLSearchParams(location.search);
    if (u.has("generar") && S.temas.includes(u.get("tema"))) { S.tema = u.get("tema"); S.vista = "videos"; S.elegidos = { tema: S.tema, set: new Set([u.get("generar")]) }; history.replaceState(null, "", "/"); }
    await cargarTema(); seguir();
  } catch (e) { $("#vista").innerHTML = `<div class="vacio"><h2>${T`No se pudo leer el proyecto`}</h2><p>${esc(e.message)}</p></div>`; }
})();
