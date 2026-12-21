{% extends 'base.html' %}
{% block title %}Профиль {{ author.username }}{% endblock %}
{% block content %}
<h1>Профиль: {{ author.username }}</h1>
<p class="muted">Публикации пользователя: {{ posts|length }}</p>
{% for post in posts %}
  <article class="post">
    <h2>{{ post.title }}</h2><small class="muted">{{ post.created }}</small>
    <p class="post-body">{{ post.body }}</p>
    {% if post.tags %}<div class="tags">{% for tag in post.tags.split(',') %}<span class="tag">#{{ tag.strip() }}</span>{% endfor %}</div>{% endif %}
    <div class="post-actions">
      {% if g.user %}<form method="post" action="{{ url_for('like', post_id=post.id) }}"><button class="like-button {% if post.liked %}liked{% endif %}" type="submit">♥ {{ post.likes_count }}</button></form>{% else %}<span>♥ {{ post.likes_count }}</span>{% endif %}
      {% if g.user and g.user.id == author.id %}<a href="{{ url_for('update', post_id=post.id) }}">Изменить</a><form method="post" action="{{ url_for('delete', post_id=post.id) }}"><button class="text-button danger" type="submit">Удалить</button></form>{% endif %}
    </div>
  </article>
{% else %}<p>У этого пользователя пока нет публикаций.</p>{% endfor %}
{% endblock %}
