/* ---------------------------------------------------------------------
   Google Analytics 4: registro del uso de la interfaz (fines académicos).
   Mismo archivo en el portal ciudadano y en el sistema de gestión; el ID de
   medición viene en el atributo data-ga de la etiqueta <script>.

   Qué se registra:
   - page_view            cada pantalla interna (las páginas no se recargan al navegar)
   - clic                 botón, enlace, pestaña o menú pulsado: elemento, tipo, zona, pantalla
   - formulario_enviado   formulario enviado (solo su nombre, nunca lo escrito)
   - seleccion            filtros elegidos en listas desplegables
   - modo_color           cambio de modo de color
   - tutorial_inicio / tutorial_paso / tutorial_fin   uso del tutorial guiado
   - y los eventos propios de cada prototipo (inicio de sesión, consulta, etc.)

   Nunca se envían datos personales: ni lo que se escribe en los campos, ni
   códigos de denuncia o de funcionario, ni PIN, DNI, nombres, correos o teléfonos.
   En localhost (pruebas) los eventos quedan en window.dataLayer y no se envían.
   --------------------------------------------------------------------- */
(function () {
  const ID = document.currentScript && document.currentScript.dataset.ga;
  const LOCAL = /^(localhost|127\.|\[::1\]|0\.0\.0\.0)/.test(location.hostname);

  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  gtag("js", new Date());
  // send_page_view:false -> las vistas las envía registrarVista() con el nombre de cada pantalla
  gtag("config", ID, { send_page_view: false, debug_mode: /[?&]ga_debug=1/.test(location.search) });
  if (ID && !LOCAL) {
    const s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtag/js?id=" + ID;
    document.head.appendChild(s);
  }

  let pantalla = "inicio", ultimaVista = null;

  // Quita cualquier dato que pudiera identificar a una persona o a un caso
  const limpiar = (texto, max = 80) => String(texto || "").replace(/\s+/g, " ").trim()
    .replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, "[correo]")
    .replace(/\b(?:D|PNP|FN|ADM|CF|CPF)[-\s]?\d{2,}[\w-]*/gi, "[código]")
    .replace(/\d[\d\s-]{4,}\d/g, "[número]")
    .slice(0, max);

  /** Registra una pantalla interna como página vista (ruta virtual /<id>). */
  window.registrarVista = function (id, titulo) {
    if (!id) return;
    pantalla = id;
    if (id === ultimaVista) return;
    ultimaVista = id;
    gtag("event", "page_view", {
      page_title: limpiar(titulo || id, 60),
      page_location: location.origin + "/" + id,
      page_path: "/" + id
    });
  };

  /** Registra un evento propio; siempre lleva la pantalla donde ocurrió. */
  window.registrarEvento = function (nombre, parametros = {}) {
    const p = { pantalla };
    for (const [k, v] of Object.entries(parametros)) p[k] = typeof v === "string" ? limpiar(v) : v;
    gtag("event", nombre, p);
  };

  window.registrarPerfil = function (perfil) {
    gtag("set", "user_properties", { perfil: perfil || "sin_sesion" });
  };

  // Elementos que muestran datos de un registro (casos, filas, conversaciones):
  // de ellos no se envía su texto, solo qué tipo de elemento es.
  const REGISTRO = "tr, .case-option, .case-card, .conversation, .conv-item, .chat-item, .user-card, .notification-item, .duty-item, [data-detail], [data-codigo]";
  const CLIC = "button, a, [role=tab], [role=button], [role=menuitem], [role=option], summary, .nav-item, input[type=checkbox], input[type=radio]";

  function etiqueta(el) {
    if (el.dataset.gaLabel) return el.dataset.gaLabel;
    const aria = el.getAttribute("aria-label") || el.getAttribute("title");
    if (el.closest(REGISTRO)) {
      const fila = el.closest(REGISTRO);
      const tipo = fila.matches("[data-detail], [data-codigo], .case-option, .case-card") ? "denuncia"
        : fila.matches("tr") ? "fila de tabla" : (fila.className.split(" ")[0] || "registro").replace(/-/g, " ");
      return (aria ? limpiar(aria, 40) + " · " : "") + tipo;
    }
    if (el.matches("input[type=checkbox], input[type=radio]")) {
      return (el.labels && el.labels[0] ? el.labels[0].innerText : el.name || el.id) + (el.checked ? " (marcado)" : " (desmarcado)");
    }
    return el.innerText || aria || el.value || el.id || el.tagName.toLowerCase();
  }

  // Zonas comunes sin id propio
  const ZONAS = [[".access-bar, .tools", "barra_accesibilidad"], [".tour-tarjeta", "tutorial"], [".topbar", "barra_superior"],
    [".sidebar", "menu_lateral"], [".navwrap, header", "cabecera"], ["footer", "pie_de_pagina"]];

  function zona(el) {
    // Zona de la pantalla: el contenedor con id más cercano (nombres del código, sin datos
    // de personas) o, si antes aparece una zona común sin id, el nombre de esa zona
    let z = el.parentElement;
    while (z && z !== document.body) {
      if (z.id && !/^(app|appView|authView|main)$/i.test(z.id)) return z.id;
      const comun = ZONAS.find(([sel]) => z.matches(sel));
      if (comun) return comun[1];
      z = z.parentElement;
    }
    return "pagina";
  }

  document.addEventListener("click", e => {
    const el = e.target.closest && e.target.closest(CLIC);
    if (!el || el.closest(".tour-tarjeta, .tour-confirmar")) return; // el tutorial tiene sus propios eventos
    registrarEvento("clic", {
      elemento: limpiar(etiqueta(el), 60) || "(sin texto)",
      tipo_elemento: el.getAttribute("role") || el.tagName.toLowerCase(),
      zona: zona(el),
      destino: el.dataset.page || el.dataset.view || ""
    });
  }, true);

  document.addEventListener("submit", e => {
    registrarEvento("formulario_enviado", { formulario: e.target.id || e.target.getAttribute("name") || "formulario" });
  }, true);

  // Filtros y opciones de listas desplegables (solo listas de categorías, nunca de personas)
  const SELECCION = /situacion|estado|tipo|modo|color|orden|perfil|rol|periodo|delito|categoria|distrito|prioridad|formato|frecuencia/i;
  document.addEventListener("change", e => {
    const el = e.target;
    if (!el.matches || !el.matches("select") || !SELECCION.test(el.id + " " + (el.name || "") + " " + (el.dataset.av || ""))) return;
    registrarEvento("seleccion", { campo: el.id || el.name || el.dataset.av || "lista", valor: limpiar(el.selectedOptions[0]?.text || el.value, 50) });
  }, true);

  // Modo de color elegido
  let modo = null;
  new MutationObserver(() => {
    const nuevo = document.body.dataset.colorMode || "normal";
    if (modo !== null && nuevo !== modo) registrarEvento("modo_color", { modo: nuevo });
    modo = nuevo;
  }).observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ["data-color-mode"] });
  document.addEventListener("DOMContentLoaded", () => { modo = document.body.dataset.colorMode || "normal"; });

  // Primera pantalla: si la aplicación no la registró al cargar, se registra la visible
  window.addEventListener("load", () => setTimeout(() => {
    if (ultimaVista) return;
    const visible = document.querySelector("main .view:not(.hidden), .auth-screen:not(.hidden), .page:not(.hidden)");
    registrarVista(visible ? visible.id : "inicio", document.title);
  }, 800));

  // Tutorial guiado (js/tour.js avisa con eventos del documento)
  document.addEventListener("tour:inicio", e => registrarEvento("tutorial_inicio", { pasos: e.detail.total, origen: e.detail.origen || "" }));
  document.addEventListener("tour:paso", e => registrarEvento("tutorial_paso", { paso: e.detail.paso, titulo_paso: e.detail.titulo }));
  document.addEventListener("tour:fin", e => registrarEvento("tutorial_fin", { resultado: e.detail.completo ? "completado" : "saltado", paso: e.detail.paso, pasos: e.detail.total }));
})();
