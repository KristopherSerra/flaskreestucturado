import ast
import os
import re
import shutil
import sqlite3

from main import DB_PATH, UPLOAD_DIR, app  # al importar main se crea la tabla

# nivel -> archivo js dentro de static/
NIVELES = {"facil": "facil.js", "medio": "medio.js", "dificil": "dificil.js"}
CORRECCIONES = {"EL EL ACTOR QUE INTRERETA": "EL ACTOR QUE INTERPRETA"}


def leer_js(ruta):
    with open(ruta, encoding="utf-8") as f:
        src = f.read()

    def lista(nombre):
        m = re.search(rf"let\s+{nombre}\s*=\s*(\[.*?\]);", src, re.S)
        return ast.literal_eval(m.group(1))

    opciones = [ast.literal_eval(x)
                for x in re.findall(r"opciones\.push\((\[.*?\])\);", src, re.S)]
    return lista("imgPreguntas"), lista("preguntas"), opciones, lista("correcta")


db = sqlite3.connect(DB_PATH)

for nivel, archivo in NIVELES.items():
    ya = db.execute("SELECT COUNT(*) FROM preguntas WHERE nivel = ?", (nivel,)).fetchone()[0]
    if ya:
        print(f"'{nivel}' ya tiene {ya} preguntas, lo salteo.")
        continue

    ruta = os.path.join(app.static_folder, archivo)
    if not os.path.exists(ruta):
        print(f"No encontré {ruta}, salteo '{nivel}'.")
        continue

    imgs, textos, ops, corr = leer_js(ruta)
    assert len(imgs) == len(textos) == len(ops) == len(corr), f"Largos distintos en {archivo}"

    for i in range(len(textos)):
        texto = re.sub(r"^\d+\.\s*", "", textos[i]).strip()  # saca el "1. "
        for malo, bueno in CORRECCIONES.items():
            texto = texto.replace(malo, bueno)
        opciones = [o.strip() for o in ops[i]]               # saca espacios sobrantes

        nombre = None
        origen = os.path.join(app.static_folder, imgs[i])
        if os.path.exists(origen):
            nombre = f"{nivel}_{imgs[i]}"
            shutil.copy(origen, os.path.join(UPLOAD_DIR, nombre))
        else:
            print("No encontré la imagen:", origen)

        db.execute(
            """INSERT INTO preguntas
               (nivel, texto, opcion_a, opcion_b, opcion_c, opcion_d, correcta, imagen)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (nivel, texto, *opciones, corr[i], nombre),
        )
    db.commit()
    print(f"Listo: {len(textos)} preguntas migradas a '{nivel}'.")

db.close()