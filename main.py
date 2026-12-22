from flask import (
    Flask, render_template,
    request,
    redirect,
    url_for,
    session,
    g,
    send_from_directory,
)
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from collections import defaultdict

app = Flask(__name__)
app.secret_key = "gizli_anahtar_degistirilmeli"

DATABASE = "galeri.db"
UPLOAD_FOLDER = "static/uploads"
MAX_CONTENT_LENGTH = 15 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                is_admin INTEGER DEFAULT 0
            )
        """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                photo_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (photo_id) REFERENCES photos (id),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """
        )

        cursor.execute(
            "SELECT id FROM users WHERE username = 'admin'"
        )
        if not cursor.fetchone():
            hashed_pw = generate_password_hash("admin1234")
            cursor.execute(
                """
                INSERT INTO users (username, password_hash, is_admin)
                VALUES (?, ?, 1)
            """,
                ("admin", hashed_pw),
            )
        db.commit()


@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor()
    user_id = session["user_id"]
    is_admin = session.get("is_admin", 0)

    if is_admin:
        cursor.execute(
            """
            SELECT p.id, p.filename, p.upload_date, u.username
            FROM photos p
            JOIN users u ON p.user_id = u.id
            ORDER BY p.upload_date DESC
        """
        )
    else:
        cursor.execute(
            """
            SELECT p.id, p.filename, p.upload_date, u.username
            FROM photos p
            JOIN users u ON p.user_id = u.id
            WHERE p.user_id = ?
            ORDER BY p.upload_date DESC
        """,
            (user_id,),
        )

    photos = cursor.fetchall()

    cursor.execute(
        """
        SELECT c.id, c.photo_id, c.content, c.created_at, u.username
        FROM comments c
        JOIN users u ON c.user_id = u.id
        ORDER BY c.created_at ASC
    """
    )
    comments_data = cursor.fetchall()
    comments = defaultdict(list)
    for c in comments_data:
        comments[c["photo_id"]].append(c)

    return render_template("index.html", photos=photos, comments=comments)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if not username or not password:
            return render_template(
                "register.html", error="Tüm alanları doldurun."
            )

        hashed_pw = generate_password_hash(password)
        db = get_db()
        try:
            cursor = db.cursor()
            cursor.execute(
                """
                INSERT INTO users (username, password_hash)
                VALUES (?, ?)
            """,
                (username, hashed_pw),
            )
            db.commit()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            return render_template(
                "register.html", error="Bu kullanıcı adı zaten alınmış."
            )

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        )
        user = cursor.fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["is_admin"] = user["is_admin"]
            return redirect(url_for("index"))
        else:
            return render_template(
                "login.html", error="Geçersiz kullanıcı adı veya şifre."
            )

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/upload", methods=["POST"])
def upload_file():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if "file" not in request.files:
        return redirect(url_for("index"))

    file = request.files["file"]
    if file.filename == "":
        return redirect(url_for("index"))

    if file:
        filename = secure_filename(file.filename)
        user_id = session["user_id"]
        safe_filename = f"{user_id}_{filename}"
        file.save(os.path.join(UPLOAD_FOLDER, safe_filename))

        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            """
            INSERT INTO photos (user_id, filename)
            VALUES (?, ?)
        """,
            (user_id, safe_filename),
        )
        db.commit()

    return redirect(url_for("index"))


@app.route("/comment/<int:photo_id>", methods=["POST"])
def add_comment(photo_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    content = request.form.get("content", "").strip()
    if not content:
        return redirect(url_for("index"))

    db = get_db()
    cursor = db.cursor()
    cursor.execute(
        """
        INSERT INTO comments (photo_id, user_id, content)
        VALUES (?, ?, ?)
    """,
        (photo_id, session["user_id"], content),
    )
    db.commit()

    return redirect(url_for("index"))


@app.route("/delete/<int:photo_id>", methods=["POST"])
def delete_file(photo_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not session.get("is_admin"):
        return "Bu işlemi yapmaya yetkiniz yok.", 403

    db = get_db()
    cursor = db.cursor()

    cursor.execute(
        "SELECT filename FROM photos WHERE id = ?", (photo_id,)
    )
    photo = cursor.fetchone()

    if photo:
        file_path = os.path.join(UPLOAD_FOLDER, photo["filename"])
        if os.path.exists(file_path):
            os.remove(file_path)

        cursor.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
        db.commit()

    return redirect(url_for("index"))


@app.route("/uploads/<filename>")
def uploaded_file(filename):
    if "user_id" not in session:
        return redirect(url_for("login"))
    return send_from_directory(UPLOAD_FOLDER, filename)


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
