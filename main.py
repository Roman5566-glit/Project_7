from flask import Flask, render_template, request, redirect, url_for
import sqlite3, os, uuid
import requests

app = Flask(__name__)
UPLOAD_FOLDER = 'static/avatars'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

DB_NAME = 'portfolio.db'

def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        # Создание таблицы, если не существует
        conn.execute('''
            CREATE TABLE IF NOT EXISTS portfolio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT,
                name TEXT,
                bio TEXT,
                github TEXT,
                telegram TEXT,
                avatar TEXT,
                skills TEXT
            )
        ''')
        # Попытка добавить колонку vip, если её нет
        try:
            conn.execute("ALTER TABLE portfolio ADD COLUMN vip INTEGER DEFAULT 0;")
        except sqlite3.OperationalError:
            pass  # колонка уже существует
        conn.commit()

@app.route('/')
def index():
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM portfolio ORDER BY vip DESC')
        portfolios = cur.fetchall()
    return render_template('all_portfolios.html', portfolios=portfolios)

@app.route('/portfolio/<uuid>')
def view_portfolio(uuid):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, bio, telegram, github, skills, avatar, vip 
        FROM portfolio 
        WHERE uuid = ?
    """, (uuid.strip(),))
    result = cursor.fetchone()
    conn.close()

    if not result:
        return "Портфолио не найдено", 404

    name, bio, telegram, github_username, skills_str, avatar, vip = result
    skills_list = [skill.strip() for skill in skills_str.split(',')]

    github_username = github_username.strip().split('/')[-1]

    github_projects = []
    try:
        response = requests.get(f'https://api.github.com/users/{github_username}/repos')
        if response.ok:
            repos = response.json()[:6]
            for repo in repos:
                github_projects.append({
                    'title': repo.get('name'),
                    'description': repo.get('description') or 'Без описания',
                    'link': repo.get('html_url')
                })
    except Exception as e:
        print(f"Ошибка при получении данных с GitHub: {e}")

    return render_template(
        'portfolio_template.html',
        name=name,
        bio=bio,
        telegram=telegram,
        avatar=avatar,
        skills=skills_list,
        projects=github_projects,
        uuid=uuid,
        vip=vip
    )

@app.route('/create', methods=['GET', 'POST'])
def create():
    if request.method == 'POST':
        user_uuid = str(uuid.uuid4())
        name = request.form['name']
        bio = request.form['bio']
        github = request.form['github']
        telegram = request.form['telegram']
        skills = request.form['skills']
        vip = 1 if request.form.get('vip') else 0

        avatar_file = request.files['avatar']
        if avatar_file and avatar_file.filename:
            avatar_filename = f"{user_uuid}_{avatar_file.filename}"
            avatar_path = os.path.join(UPLOAD_FOLDER, avatar_filename)
            avatar_file.save(avatar_path)
            avatar = f"avatars/{avatar_filename}"
        else:
            avatar = "placeholder.png"

        with sqlite3.connect(DB_NAME) as conn:
            conn.execute('''
                INSERT INTO portfolio (uuid, name, bio, github, telegram, avatar, skills, vip)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_uuid, name, bio, github, telegram, avatar, skills, vip))
            conn.commit()
        return redirect('/')
    return render_template('create_portfolio.html')

@app.route('/delete/<uuid>', methods=['POST'])
def delete_portfolio(uuid):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute("SELECT avatar FROM portfolio WHERE uuid = ?", (uuid,))
        avatar_row = cur.fetchone()

        if avatar_row:
            avatar_path = avatar_row[0]
            full_path = os.path.join('static', avatar_path)
            if os.path.exists(full_path) and avatar_path != 'placeholder.png':
                os.remove(full_path)

        cur.execute("DELETE FROM portfolio WHERE uuid = ?", (uuid,))
        conn.commit()
    return redirect('/')

if __name__ == '__main__':
    init_db()
    app.run(debug=True)