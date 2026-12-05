// Chat de soporte: bot primero; pasa a una persona si se pide o tras 2 minutos
const chat = document.getElementById("chat");
if (chat) {
  const ESPERA_MS = 120000;
  const lista = document.getElementById("chat-mensajes");
  const texto = document.getElementById("chat-texto");
  const flotante = document.querySelector(".flotante");
  let sondeo, firma = "";

  const leer = (k) => { try { return sessionStorage.getItem(k) || ""; } catch { return ""; } };
  const anotar = (k, v) => { try { sessionStorage.setItem(k, v); } catch { /* sin almacenamiento */ } };
  let token = leer("chat"), inicio = Number(leer("chat-inicio")) || 0, estado = "bot";

  async function enviar(ruta, datos = {}) {
    const cuerpo = new URLSearchParams({ csrf: document.querySelector('meta[name="csrf"]').content, token, ...datos });
    const r = await fetch(`/soporte/${ruta}`, { method: "POST", body: cuerpo });
    if (!r.ok) throw new Error(r.status);
    pintar(await r.json());
  }

  function pintar(d) {
    if (d.token !== token) { inicio = 0; anotar("chat-inicio", "0"); }
    token = d.token;
    estado = d.estado;
    anotar("chat", token);
    const nueva = JSON.stringify(d.mensajes);
    if (nueva !== firma) {
      firma = nueva;
      lista.replaceChildren(...d.mensajes.map((m) => {
        const li = document.createElement("li");
        li.className = `de-${m.autor}`;
        li.textContent = m.texto;
        return li;
      }));
      lista.scrollTop = lista.scrollHeight;
    }
    document.getElementById("chat-estado").textContent =
      { bot: "Asistente automático", humano: "En manos de soporte", cerrado: "Chat cerrado" }[estado];
    document.getElementById("chat-persona").hidden = estado !== "bot";
    document.getElementById("chat-ia").hidden = !(d.ia && estado === "bot");
    const wa = document.getElementById("chat-whatsapp");
    wa.hidden = !d.whatsapp;
    if (d.whatsapp) wa.href = d.whatsapp;
  }

  const fallo = () => (document.getElementById("chat-estado").textContent = "Sin conexión. Recarga la página.");

  const casillaIA = document.getElementById("chat-ia-si");
  casillaIA.checked = leer("chat-ia") === "si";
  casillaIA.addEventListener("change", () => anotar("chat-ia", casillaIA.checked ? "si" : ""));

  async function revisar() {
    try {
      if (estado === "bot" && inicio && Date.now() - inicio > ESPERA_MS) await enviar("persona");
      else if (token) await enviar("leer");
    } catch { fallo(); }
  }

  async function abrir() {
    chat.hidden = false;
    flotante.hidden = true;
    anotar("chat-abierto", "1");
    try { await enviar(token ? "leer" : "abrir"); }
    catch { token = ""; try { await enviar("abrir"); } catch { fallo(); } }
    clearInterval(sondeo);
    sondeo = setInterval(revisar, 6000);
    texto.focus();
  }

  document.querySelectorAll("[data-abrir-chat]").forEach((b) => b.addEventListener("click", abrir));
  document.getElementById("chat-cerrar").addEventListener("click", () => {
    chat.hidden = true;
    flotante.hidden = false;
    anotar("chat-abierto", "");
    clearInterval(sondeo);
  });
  document.getElementById("chat-persona").addEventListener("click", () => enviar("persona").catch(fallo));
  document.getElementById("chat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const mensaje = texto.value.trim();
    if (!mensaje) return;
    texto.value = "";
    try {
      await enviar("mensaje", { texto: mensaje, ia: casillaIA.checked ? "si" : "" });
      if (!inicio) { inicio = Date.now(); anotar("chat-inicio", String(inicio)); }
    } catch { texto.value = mensaje; fallo(); }
  });
  if (leer("chat-abierto")) abrir();
}
