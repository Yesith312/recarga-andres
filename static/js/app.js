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
document.querySelectorAll("form").forEach((f) =>
  f.addEventListener("submit", () => {
    const b = f.querySelector("button.boton");
    if (b) setTimeout(() => (b.disabled = true), 0);
  })
);
window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });
