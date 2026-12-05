// Resumen del paquete elegido y botones de copiar
const nombre = document.getElementById("r-nombre");
const precio = document.getElementById("r-precio");

function pintarResumen() {
  const elegido = document.querySelector('input[name="paquete"]:checked');
  if (!nombre || !elegido) return;
  nombre.textContent = elegido.dataset.nombre;
  precio.textContent = elegido.dataset.precio;
}

document.addEventListener("change", pintarResumen);
pintarResumen();

document.querySelectorAll("[data-copiar]").forEach((boton) => {
  boton.addEventListener("click", async () => {
    const texto = document.getElementById(boton.dataset.copiar).textContent.trim();
    const original = boton.textContent;
    try {
      await navigator.clipboard.writeText(texto);
      boton.textContent = "Copiado";
    } catch {
      boton.textContent = "Selecciónalo y cópialo";
    }
    setTimeout(() => (boton.textContent = original), 2000);
  });
});

// Evita pedidos duplicados por doble clic
document.querySelectorAll("form:not([data-sin-bloqueo])").forEach((f) =>
  f.addEventListener("submit", (e) => {
    const b = e.submitter;
    if (b) setTimeout(() => (b.disabled = true), 0);
  })
);
window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });

// Verificación de la cuenta por ID
const botonVerificar = document.getElementById("verificar");
if (botonVerificar) {
  const campo = document.getElementById("jugador_id");
  const token = document.getElementById("verificacion");
  const caja = document.getElementById("cuenta");
  const confirmo = document.getElementById("confirmo");
  const poner = (id, texto) => (document.getElementById(id).textContent = texto);

  function reiniciar() {
    token.value = "";
    confirmo.checked = false;
    caja.hidden = true;
  }

  async function verificar() {
    reiniciar();
    const id = campo.value.trim();
    botonVerificar.disabled = true;
    botonVerificar.textContent = "Verificando…";
    let r = {};
    try {
      const cuerpo = new URLSearchParams({ csrf: document.querySelector('meta[name="csrf"]').content, jugador_id: id });
      const respuesta = await fetch("/verificar", { method: "POST", body: cuerpo });
      if (respuesta.status === 429) r = { mensaje: "Hiciste muchas consultas. Espera unos minutos." };
      else r = await respuesta.json();
    } catch {
      r = { mensaje: "No se pudo verificar. Recarga la página e inténtalo otra vez." };
    }
    botonVerificar.disabled = false;
    botonVerificar.textContent = "Verificar cuenta";
    if (campo.value.trim() !== id) return;
    const c = r.cuenta;
    caja.hidden = false;
    poner("cuenta-nombre", c ? c.nombre : r.mensaje);
    poner("cuenta-detalle", c ? [c.nivel && `Nivel ${c.nivel}`, c.region && `Región ${c.region}`, c.likes && `${c.likes} me gusta`, c.clan && `Clan ${c.clan}`].filter(Boolean).join(", ") : "");
    document.getElementById("cuenta-confirmar").hidden = !r.token;
    poner("confirmo-texto", c ? "Sí, esta es mi cuenta" : `Revisé que mi ID es ${id} y asumo que es correcto`);
    token.value = r.token || "";
  }

  botonVerificar.addEventListener("click", verificar);
  campo.addEventListener("input", reiniciar);
  campo.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); verificar(); } });
  // si el formulario volvió con errores, se verifica de nuevo
  if (campo.value) verificar();
}
