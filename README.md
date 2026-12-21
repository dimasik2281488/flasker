# Flask-блог

## Запуск в Visual Studio Code (Windows)

1. Распакуй архив и открой эту папку в VS Code.
2. Открой **Terminal → New Terminal**.
3. Выполни команды:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

4. Открой в браузере http://127.0.0.1:5000

## Выполнено по заданию
- Приветствие через `g.user.username` в `base.html`.
- `required` у заголовка в `create.html` и `update.html`.
- Обработка `sqlite3.Error`, `flash()` и `redirect()` в `create()`.
- Счётчик постов на главной странице через `len(posts)`.
- Отдельный CSS-класс `.flash.error`.

Примечание: это самостоятельный учебный вариант, поскольку исходные файлы проекта не предоставлены. Здесь `g.user` — демонстрационный пользователь; в проекте с реальной авторизацией его нужно заменить существующей загрузкой пользователя.
