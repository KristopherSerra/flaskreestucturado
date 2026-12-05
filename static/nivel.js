// Mismos arrays globales que antes definían facil.js / medio.js / dificil.js
let preguntas = [];
let imgPreguntas = [];
let opciones = [];
let correcta = [];

document.addEventListener("DOMContentLoaded", async () => {
    const boton = document.getElementById("btn-comenzar");
    boton.disabled = true;

    try {
        const res = await fetch("/api/preguntas/" + NIVEL);
        const data = await res.json();

        if (data.length === 0) {
            boton.textContent = "TODAVÍA NO HAY PREGUNTAS";
            return;
        }

        preguntas = data.map((p, i) => (i + 1) + ". " + p.pregunta.toUpperCase());
        imgPreguntas = data.map(p => p.imagen || "1.png"); // 1.png = imagen por defecto
        opciones = data.map(p => p.opciones);
        correcta = data.map(p => p.correcta);

        boton.disabled = false;
    } catch (e) {
        boton.textContent = "ERROR AL CARGAR PREGUNTAS";
    }
});