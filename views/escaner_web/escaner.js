/* Escáner de códigos de barras de SAVA (componente de Streamlit sin compilación).
 *
 * - Usa la cámara de atrás (facingMode "environment") solo cuando la persona toca «Escanear».
 * - Lee EAN-13, EAN-8, UPC-A, UPC-E y Code 128. Si el navegador trae BarcodeDetector (Chrome en Android) lo
 *   usa; si no (iPhone), decodifica con @zxing/library copiado en esta carpeta. Sin IA, sin internet.
 * - La imagen nunca sale del celular: a Python solo se le envía el texto del código.
 * - Apaga la cámara apenas lee un código y lo envía una sola vez (cada lectura lleva un número propio).
 * - Protocolo de componentes de Streamlit (versión 1): componentReady → render → setComponentValue.
 */
(function () {
  "use strict";

  var FORMATOS_NATIVOS = ["ean_13", "ean_8", "upc_a", "upc_e", "code_128"];
  var PALETA = /^:root\{(--sb-[a-z-]+:#[0-9A-Fa-f]{6};)+\}$/;
  var LECTURAS_IGUALES = 2; // misma lectura en 2 cuadros seguidos antes de aceptarla
  var INTERVALO_MS = 140;
  var MAX_SEGUNDOS = 90; // se apaga sola si no lee nada

  var abrir = document.getElementById("abrir");
  var cerrar = document.getElementById("cerrar");
  var visor = document.getElementById("visor");
  var video = document.getElementById("video");
  var lienzo = document.getElementById("lienzo");
  var msg = document.getElementById("msg");

  var flujo = null;
  var temporizador = null;
  var inicio = 0;
  var detector = null;
  var lectorZxing = null;
  var ultimo = "";
  var repeticiones = 0;
  var ocupado = false;
  var semilla = String(Date.now()) + "-" + Math.floor(Math.random() * 1e9);
  var contador = 0;

  function enviar(tipo, datos) {
    var m = { isStreamlitMessage: true, type: tipo };
    for (var k in datos) { if (Object.prototype.hasOwnProperty.call(datos, k)) { m[k] = datos[k]; } }
    window.parent.postMessage(m, "*");
  }

  function altura() {
    enviar("streamlit:setFrameHeight", { height: Math.ceil(document.body.scrollHeight) + 4 });
  }

  function mensaje(texto, esError) {
    msg.textContent = texto;
    msg.className = esError ? "msg error" : "msg";
    altura();
  }

  function aplicarPaleta(css) {
    if (typeof css === "string" && PALETA.test(css)) {
      document.getElementById("paleta").textContent = css;
    }
  }

  window.addEventListener("message", function (ev) {
    if (ev.source !== window.parent) { return; }  // only Streamlit (our parent page) talks to us
    var d = ev.data;
    if (!d || d.type !== "streamlit:render") { return; }
    var args = d.args || {};
    aplicarPaleta(args.paleta);
    if (typeof args.texto_boton === "string" && args.texto_boton) { abrir.textContent = args.texto_boton.slice(0, 60); }
    altura();
  });

  function apagar() {
    if (temporizador) { clearInterval(temporizador); temporizador = null; }
    if (flujo) { flujo.getTracks().forEach(function (t) { t.stop(); }); flujo = null; }
    video.srcObject = null;
    visor.className = "visor";
    cerrar.hidden = true;
    abrir.disabled = false;
    altura();
  }

  function soloDigitosValidos(texto) {
    // GTIN (8, 12, 13 o 14 dígitos): revisa el dígito de control aquí también, así no se envía una lectura mala.
    if (!/^\d+$/.test(texto) || [8, 12, 13, 14].indexOf(texto.length) < 0) { return true; }
    var suma = 0;
    for (var i = texto.length - 2, peso = 3; i >= 0; i--, peso = 4 - peso) { suma += Number(texto[i]) * peso; }
    return (10 - (suma % 10)) % 10 === Number(texto[texto.length - 1]);
  }

  function esGtin(formato) {
    // El dígito de control solo existe en EAN y UPC. Un Code 128 de 8 dígitos (las etiquetas internas)
    // no lo trae, así que ahí no se revisa.
    return /ean|upc/i.test(String(formato || ""));
  }

  function aceptar(texto, formato) {
    texto = String(texto || "").replace(/\s+/g, "").slice(0, 40);
    if (!texto || (esGtin(formato) && !soloDigitosValidos(texto))) { ultimo = ""; repeticiones = 0; return; }
    if (texto === ultimo) { repeticiones += 1; } else { ultimo = texto; repeticiones = 1; }
    if (repeticiones < LECTURAS_IGUALES) { return; }
    apagar();
    contador += 1;
    enviar("streamlit:setComponentValue", {
      value: { codigo: texto, lectura: semilla + "-" + contador },
      dataType: "json"
    });
    msg.innerHTML = "";
    var t = document.createElement("span");
    t.textContent = "Leído: ";
    var c = document.createElement("span");
    c.className = "leido";
    c.textContent = texto;
    msg.appendChild(t);
    msg.appendChild(c);
    msg.className = "msg";
    abrir.textContent = "📷 Escanear otro";
    ultimo = "";
    repeticiones = 0;
    altura();
  }

  function cuadro() {
    // Recorta la franja del centro (donde está la guía): menos píxeles = lectura más rápida.
    var w = video.videoWidth, h = video.videoHeight;
    if (!w || !h) { return null; }
    var alto = Math.round(h * 0.45), y = Math.round((h - alto) / 2);
    var ancho = Math.min(w, 1280), x = Math.round((w - ancho) / 2);
    lienzo.width = ancho;
    lienzo.height = alto;
    var ctx = lienzo.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(video, x, y, ancho, alto, 0, 0, ancho, alto);
    return lienzo;
  }

  function leerZxing(c) {
    if (!lectorZxing) {
      var Z = window.ZXing;
      var pistas = new Map();
      pistas.set(Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8,
        Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E, Z.BarcodeFormat.CODE_128]);
      pistas.set(Z.DecodeHintType.TRY_HARDER, true);
      lectorZxing = new Z.MultiFormatReader();
      lectorZxing.setHints(pistas);
    }
    var Z2 = window.ZXing;
    var fuente = new Z2.HTMLCanvasElementLuminanceSource(c);
    var mapa = new Z2.BinaryBitmap(new Z2.HybridBinarizer(fuente));
    try {
      var r = lectorZxing.decodeWithState(mapa);
      return { texto: r.getText(), formato: Z2.BarcodeFormat[r.getBarcodeFormat()] };
    } catch (e) {
      return null; // NotFoundException: en este cuadro no hay código; se intenta con el siguiente
    } finally {
      lectorZxing.reset();
    }
  }

  function revisar() {
    if (ocupado || !flujo) { return; }
    if ((Date.now() - inicio) / 1000 > MAX_SEGUNDOS) {
      apagar();
      mensaje("No leí ningún código. Toca «Escanear» para intentar otra vez, con más luz y el código quieto.", false);
      return;
    }
    var c = cuadro();
    if (!c) { return; }
    ocupado = true;
    if (detector) {
      detector.detect(c).then(function (r) {
        if (r && r.length) { aceptar(r[0].rawValue, r[0].format); }
      }).catch(function () { detector = null; }).then(function () { ocupado = false; });
      return;
    }
    try {
      var leido = leerZxing(c);
      if (leido && leido.texto) { aceptar(leido.texto, leido.formato); }
    } finally {
      ocupado = false;
    }
  }

  function prepararDetector() {
    if (!("BarcodeDetector" in window)) { return Promise.resolve(null); }
    return window.BarcodeDetector.getSupportedFormats().then(function (soportados) {
      var usar = FORMATOS_NATIVOS.filter(function (f) { return soportados.indexOf(f) >= 0; });
      return usar.indexOf("ean_13") >= 0 ? new window.BarcodeDetector({ formats: usar }) : null;
    }).catch(function () { return null; });
  }

  function errorCamara(e) {
    var n = e && e.name;
    if (n === "NotAllowedError" || n === "SecurityError") {
      return "No hay permiso para usar la cámara. Toca el candado junto a la dirección, permite la cámara y " +
        "vuelve a intentar. También puedes escribir el código abajo.";
    }
    if (n === "NotFoundError" || n === "OverconstrainedError") {
      return "Este equipo no tiene cámara disponible. Escribe el código abajo o use un lector USB.";
    }
    if (n === "NotReadableError" || n === "AbortError") {
      return "La cámara está ocupada por otra aplicación. Ciérrala y vuelve a intentar.";
    }
    return "No pude abrir la cámara. Escribe el código abajo o use el lector USB.";
  }

  abrir.addEventListener("click", function () {
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      mensaje("La cámara solo funciona en una página segura (https) y en un navegador actualizado. " +
        "Escribe el código abajo.", true);
      return;
    }
    if (!window.ZXing && !("BarcodeDetector" in window)) {
      mensaje("No se pudo cargar el lector de códigos. Recarga la página o escriba el código abajo.", true);
      return;
    }
    abrir.disabled = true;
    mensaje("Abriendo la cámara…", false);
    prepararDetector().then(function (d) {
      detector = d;
      return navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } }
      });
    }).then(function (s) {
      flujo = s;
      video.srcObject = s;
      visor.className = "visor activo";
      cerrar.hidden = false;
      return video.play();
    }).then(function () {
      inicio = Date.now();
      mensaje("Pon el código dentro del recuadro, derecho y quieto.", false);
      temporizador = setInterval(revisar, INTERVALO_MS);
    }).catch(function (e) {
      apagar();
      mensaje(errorCamara(e), true);
    });
  });

  cerrar.addEventListener("click", function () {
    apagar();
    mensaje("Cámara cerrada.", false);
  });

  document.addEventListener("visibilitychange", function () {
    if (document.hidden && flujo) { apagar(); mensaje("Cámara cerrada.", false); }
  });
  window.addEventListener("pagehide", apagar);

  enviar("streamlit:componentReady", { apiVersion: 1 });
  altura();
})();
