import sqlite3
from pathlib import Path
from flask import Flask, flash, g, redirect, render_template, request, url_for

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key"
app.config["DATABASE"] = Path(app.root_path) / "blog.sqlite"

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    get_db().execute("""CREATE TABLE IF NOT EXISTS post (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    get_db().commit()

@app.before_request
def setup_request():
    init_db()
    # Демонстрационный пользователь. В проекте с авторизацией используй её g.user.
    g.user = {"username": "Пользователь"}

@app.route("/")
def index():
    posts = get_db().execute(
        "SELECT id, title, body, created FROM post ORDER BY created DESC"
    ).fetchall()
    return render_template("index.html", posts=posts, post_count=len(posts))

@app.route("/create", methods=("GET", "POST"))
def create():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if not title:
            flash("Заголовок обязателен.", "error")
        elif not body:
            flash("Текст записи обязателен.", "error")
        else:
            try:
                db = get_db()
                db.execute("INSERT INTO post (title, body) VALUES (?, ?)", (title, body))
                db.commit()
            except sqlite3.Error:
                flash("Не удалось сохранить пост.", "error")
                return redirect(url_for("create"))
            flash("Пост успешно создан.", "success")
            return redirect(url_for("index"))
    return render_template("create.html")

@app.route("/<int:post_id>/update", methods=("GET", "POST"))
def update(post_id):
    post = get_db().execute(
        "SELECT id, title, body FROM post WHERE id = ?", (post_id,)
    ).fetchone()
    if post is None:
        return "Пост не найден", 404
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if not title:
            flash("Заголовок обязателен.", "error")
        elif not body:
            flash("Текст записи обязателен.", "error")
        else:
            try:
                db = get_db()
                db.execute("UPDATE post SET title=?, body=? WHERE id=?",
                           (title, body, post_id))
                db.commit()
            except sqlite3.Error:
                flash("Не удалось обновить пост.", "error")
                return redirect(url_for("update", post_id=post_id))
            flash("Пост обновлён.", "success")
            return redirect(url_for("index"))
    return render_template("update.html", post=post)

@app.route("/<int:post_id>/delete", methods=("POST",))
def delete(post_id):
    db = get_db()
    db.execute("DELETE FROM post WHERE id = ?", (post_id,))
    db.commit()
    flash("Пост удалён.", "success")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
