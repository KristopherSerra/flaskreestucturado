import os
import sqlite3
import uuid
from functools import wraps

from flask import (Flask, render_template, request, redirect,
                   url_for, session, jsonify, flash, g)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "cambiame-por-algo-largo")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "cambiame")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB por imagen

DB_PATH = "preguntas.db"
UPLOAD_DIR = os.path.join(app.static_folder, "uploads")
EXTENSIONES = {"png", "jpg", "jpeg", "gif", "webp", "svg"}
NIVELES = ["facil", "medio", "dificil"]

os.makedirs(UPLOAD_DIR, exist_ok=True)


# ---------- Base de datos ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def cerrar_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS preguntas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nivel TEXT NOT NULL,
                texto TEXT NOT NULL,
                opcion_a TEXT NOT NULL,
                opcion_b TEXT NOT NULL,
                opcion_c TEXT NOT NULL,
                opcion_d TEXT NOT NULL,
                correcta INTEGER NOT NULL CHECK (correcta BETWEEN 0 AND 3),
                imagen TEXT
            )
        """)


# ---------- Páginas del juego (mismas URLs de siempre) ----------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/Dificultad")
def Main():
    return render_template("Dificultad.html")


@app.route("/Facil", defaults={"nivel": "facil"})
@app.route("/Medio", defaults={"nivel": "medio"})
@app.route("/Dificil", defaults={"nivel": "dificil"})
def jugar(nivel):
    return render_template("nivel.html", nivel=nivel)


# ---------- API que consume tu JS ----------
@app.route("/api/preguntas/<nivel>")
def api_preguntas(nivel):
    filas = get_db().execute(
        "SELECT * FROM preguntas WHERE nivel = ? ORDER BY id", (nivel,)
    ).fetchall()
    return jsonify([
        {
            "id": f["id"],
            "pregunta": f["texto"],
            "opciones": [f["opcion_a"], f["opcion_b"], f["opcion_c"], f["opcion_d"]],
            "correcta": f["correcta"],
            "imagen": "uploads/" + f["imagen"] if f["imagen"] else None,
        }
        for f in filas
    ])

# ---------- Admin ----------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Contraseña incorrecta")
    return render_template("login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("index"))


def guardar_imagen(archivo):
    if not archivo or not archivo.filename:
        return None
    ext = archivo.filename.rsplit(".", 1)[-1].lower()
    if ext not in EXTENSIONES:
        return None
    nombre = f"{uuid.uuid4().hex}.{ext}"
    archivo.save(os.path.join(UPLOAD_DIR, nombre))
    return nombre


@app.route("/admin", methods=["GET", "POST"])
@login_required
def admin():
    db = get_db()
    if request.method == "POST":
        f = request.form
        nivel = f.get("nivel")
        opciones = [f.get(k, "").strip() for k in ("a", "b", "c", "d")]
        texto = f.get("texto", "").strip()
        correcta = f.get("correcta", "")

        if (nivel not in NIVELES or not texto or not all(opciones)
                or correcta not in ("0", "1", "2", "3")):
            flash("Completá todos los campos")
        else:
            imagen = guardar_imagen(request.files.get("imagen"))
            db.execute(
                """INSERT INTO preguntas
                   (nivel, texto, opcion_a, opcion_b, opcion_c, opcion_d, correcta, imagen)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (nivel, texto, *opciones, int(correcta), imagen),
            )
            db.commit()
            flash("Pregunta agregada")
        return redirect(url_for("admin"))

    preguntas = db.execute("SELECT * FROM preguntas ORDER BY nivel, id").fetchall()
    return render_template("admin.html", preguntas=preguntas, niveles=NIVELES)


@app.route("/admin/eliminar/<int:id>", methods=["POST"])
@login_required
def eliminar(id):
    db = get_db()
    fila = db.execute("SELECT imagen FROM preguntas WHERE id = ?", (id,)).fetchone()
    if fila and fila["imagen"]:
        ruta = os.path.join(UPLOAD_DIR, fila["imagen"])
        if os.path.exists(ruta):
            os.remove(ruta)
    db.execute("DELETE FROM preguntas WHERE id = ?", (id,))
    db.commit()
    return redirect(url_for("admin"))


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=2024)