import sqlite3
from functools import wraps
from pathlib import Path

from flask import (
    Flask, abort, flash, g, redirect, render_template, request,
    session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key-before-publishing"
app.config["DATABASE"] = Path(app.root_path) / "blog.sqlite"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create new tables and safely add fields to an older blog database."""
    db = get_db()
    db.execute("""CREATE TABLE IF NOT EXISTS user (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS post (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        author_id INTEGER,
        tags TEXT NOT NULL DEFAULT '',
        FOREIGN KEY (author_id) REFERENCES user (id)
    )""")

    # Migration for the first version of this project.
    columns = {row[1] for row in db.execute("PRAGMA table_info(post)")}
    if "author_id" not in columns:
        db.execute("ALTER TABLE post ADD COLUMN author_id INTEGER REFERENCES user(id)")
    if "tags" not in columns:
        db.execute("ALTER TABLE post ADD COLUMN tags TEXT NOT NULL DEFAULT ''")

    db.execute("""CREATE TABLE IF NOT EXISTS like_post (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        UNIQUE (post_id, user_id),
        FOREIGN KEY (post_id) REFERENCES post (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES user (id) ON DELETE CASCADE
    )""")
    db.commit()


@app.before_request
def load_logged_in_user():
    init_db()
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = get_db().execute(
            "SELECT id, username FROM user WHERE id = ?", (user_id,)
        ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Сначала войдите в аккаунт.", "error")
            return redirect(url_for("login"))
        return view(**kwargs)
    return wrapped_view


def clean_tags(raw_tags):
    """Convert comma-separated tags into a clean, unique comma-separated string."""
    tags = []
    for tag in raw_tags.split(","):
        tag = tag.strip().lstrip("#")
        if tag and tag.lower() not in {item.lower() for item in tags}:
            tags.append(tag)
    return ", ".join(tags)


@app.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        error = None
        if not username:
            error = "Введите имя пользователя."
        elif len(username) < 3:
            error = "Имя пользователя должно содержать минимум 3 символа."
        elif not password:
            error = "Введите пароль."
        elif len(password) < 6:
            error = "Пароль должен содержать минимум 6 символов."
        elif db.execute("SELECT id FROM user WHERE username = ?", (username,)).fetchone():
            error = "Такое имя пользователя уже занято."

        if error:
            flash(error, "error")
        else:
            cursor = db.execute(
                "INSERT INTO user (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password)),
            )
            db.commit()
            session.clear()
            session["user_id"] = cursor.lastrowid
            # Posts from the first, pre-authentication version had no owner.
            # Assign those legacy posts to the first account that registers.
            db.execute("UPDATE post SET author_id = ? WHERE author_id IS NULL", (cursor.lastrowid,))
            db.commit()
            flash("Аккаунт создан. Добро пожаловать!", "success")
            return redirect(url_for("index"))
    return render_template("auth.html", mode="register")


@app.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM user WHERE username = ?", (username,)
        ).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Неверное имя пользователя или пароль.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash("Вы вошли в аккаунт.", "success")
            return redirect(url_for("index"))
    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("index"))


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "new")
    order = "ASC" if sort == "old" else "DESC"
    sql = f"""SELECT p.id, p.title, p.body, p.created, p.tags, p.author_id,
                     u.username AS author,
                     (SELECT COUNT(*) FROM like_post l WHERE l.post_id = p.id) AS likes_count,
                     EXISTS(SELECT 1 FROM like_post l WHERE l.post_id = p.id AND l.user_id = ?) AS liked
              FROM post p LEFT JOIN user u ON u.id = p.author_id
              WHERE p.title LIKE ?
              ORDER BY p.created {order}, p.id {order}"""
    posts = get_db().execute(sql, (g.user["id"] if g.user else -1, f"%{q}%")).fetchall()
    return render_template("index.html", posts=posts, q=q, sort=sort)


@app.route("/create", methods=("GET", "POST"))
@login_required
def create():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        tags = clean_tags(request.form.get("tags", ""))
        if not title:
            flash("Заголовок обязателен.", "error")
        elif not body:
            flash("Текст записи обязателен.", "error")
        else:
            try:
                db = get_db()
                db.execute(
                    "INSERT INTO post (title, body, author_id, tags) VALUES (?, ?, ?, ?)",
                    (title, body, g.user["id"], tags),
                )
                db.commit()
            except sqlite3.Error:
                flash("Не удалось сохранить пост.", "error")
                return redirect(url_for("create"))
            flash("Пост успешно создан.", "success")
            return redirect(url_for("index"))
    return render_template("create.html")


@app.route("/<int:post_id>/update", methods=("GET", "POST"))
@login_required
def update(post_id):
    post = get_db().execute(
        "SELECT id, title, body, tags, author_id FROM post WHERE id = ?", (post_id,)
    ).fetchone()
    if post is None:
        abort(404)
    if post["author_id"] != g.user["id"]:
        abort(403)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        tags = clean_tags(request.form.get("tags", ""))
        if not title:
            flash("Заголовок обязателен.", "error")
        elif not body:
            flash("Текст записи обязателен.", "error")
        else:
            get_db().execute(
                "UPDATE post SET title = ?, body = ?, tags = ? WHERE id = ?",
                (title, body, tags, post_id),
            )
            get_db().commit()
            flash("Пост обновлён.", "success")
            return redirect(url_for("index"))
    return render_template("update.html", post=post)


@app.route("/like/<int:post_id>", methods=("POST",))
@login_required
def like(post_id):
    db = get_db()
    post = db.execute("SELECT id FROM post WHERE id = ?", (post_id,)).fetchone()
    if post is None:
        abort(404)
    existing = db.execute(
        "SELECT id FROM like_post WHERE post_id = ? AND user_id = ?",
        (post_id, g.user["id"]),
    ).fetchone()
    if existing:
        db.execute("DELETE FROM like_post WHERE post_id = ? AND user_id = ?",
                    (post_id, g.user["id"]))
    else:
        db.execute("INSERT OR IGNORE INTO like_post (post_id, user_id) VALUES (?, ?)",
                    (post_id, g.user["id"]))
    db.commit()
    return redirect(request.referrer or url_for("index"))


@app.route("/delete/<int:post_id>", methods=("POST",))
@login_required
def delete(post_id):
    db = get_db()
    post = db.execute("SELECT id, author_id FROM post WHERE id = ?", (post_id,)).fetchone()
    if post is None:
        abort(404)
    if post["author_id"] != g.user["id"]:
        abort(403)
    db.execute("DELETE FROM post WHERE id = ?", (post_id,))
    db.commit()
    flash("Пост удалён.", "success")
    return redirect(url_for("index"))


@app.route("/user/<username>")
def profile(username):
    author = get_db().execute(
        "SELECT id, username FROM user WHERE username = ?", (username,)
    ).fetchone()
    if author is None:
        abort(404)
    posts = get_db().execute(
        """SELECT p.id, p.title, p.body, p.created, p.tags,
                  (SELECT COUNT(*) FROM like_post l WHERE l.post_id = p.id) AS likes_count,
                  EXISTS(SELECT 1 FROM like_post l WHERE l.post_id = p.id AND l.user_id = ?) AS liked
           FROM post p WHERE p.author_id = ? ORDER BY p.created DESC""",
        (g.user["id"] if g.user else -1, author["id"]),
    ).fetchall()
    return render_template("profile.html", author=author, posts=posts)


if __name__ == "__main__":
    app.run(debug=True)

