import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, template_folder='.', static_folder='.')

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    # Таблица пользователей
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    # Таблица постов
    conn.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            text TEXT NOT NULL,
            image_url TEXT,
            created_at TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Маршруты страниц
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/event.html')
def event_page():
    return render_template('event.html')

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# API Маршруты
@app.route('/api/auth', methods=['POST'])
def auth():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'status': 'error', 'message': 'Заполните все поля'}), 400

    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()

    if user:
        # Пользователь существует -> Проверяем пароль
        if check_password_hash(user['password'], password):
            conn.close()
            return jsonify({'status': 'success', 'action': 'login', 'username': username})
        else:
            conn.close()
            return jsonify({'status': 'wrong_password', 'message': 'Неверный пароль для этого ника.'}), 401
    else:
        # Пользователя нет -> Регистрируем автоматически
        hashed_password = generate_password_hash(password)
        try:
            conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_password))
            conn.commit()
            conn.close()
            return jsonify({'status': 'success', 'action': 'register', 'username': username})
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Ошибка создания аккаунта'}), 500

@app.route('/api/posts', methods=['GET'])
def get_posts():
    conn = get_db_connection()
    posts = conn.execute('SELECT * FROM posts ORDER BY id DESC').fetchall()
    conn.close()
    
    posts_list = []
    for post in posts:
        posts_list.append({
            'username': post['username'],
            'text': post['text'],
            'image_url': post['image_url'],
            'created_at': post['created_at']
        })
    return jsonify(posts_list)

@app.route('/api/posts', methods=['POST'])
def create_post():
    username = request.form.get('username')
    text = request.form.get('text', '').strip()
    
    if not username:
        return jsonify({'error': 'Вы не авторизованы'}), 401
    if not text and 'image' not in request.files:
        return jsonify({'error': 'Пост не может быть пустым'}), 400

    image_url = None
    if 'image' in request.files:
        file = request.files['image']
        if file and allowed_file(file.filename):
            filename = secure_filename(f"{datetime.now().timestamp()}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_url = f"/uploads/{filename}"

    now = datetime.now().strftime("%H:%M")
    
    conn = get_db_connection()
    conn.execute('INSERT INTO posts (username, text, image_url, created_at) VALUES (?, ?, ?, ?)',
                 (username, text, image_url, now))
    conn.commit()
    conn.close()

    return jsonify({'success': True})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
  
