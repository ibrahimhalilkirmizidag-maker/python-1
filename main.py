import sqlite3
import os
import uuid
from werkzeug.utils import secure_filename
from flask import Flask, request, session, redirect, url_for, render_template_string, send_from_directory, jsonify

app = Flask(__name__)
app.secret_key = 'gizli_anahtar'

# Maksimum 15 MB dosya boyutu sınırı
app.config['MAX_CONTENT_LENGTH'] = 15 * 1024 * 1024

UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def init_db():
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS photos 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, filename TEXT, uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()

init_db()

@app.errorhandler(413)
def request_entity_too_large(error):
    return "Yüklemeye çalıştığınız dosya çok büyük. Maksimum boyut 15 MB olmalıdır.", 413

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return "Bu kullanıcı adı zaten alınmış."
        finally:
            conn.close()

    return '''
    <!DOCTYPE html>
    <html class="dark">
    <head>
        <meta charset="UTF-8">
        <script src="https://cdn.tailwindcss.com"></script>
        <title>Kayıt Ol</title>
    </head>
    <body class="bg-gray-900 text-white flex items-center justify-center min-h-screen">
        <div class="bg-gray-800 p-8 rounded-xl shadow-lg w-full max-w-md border border-gray-700">
            <h2 class="text-2xl font-bold mb-6 text-center">Hesap Oluştur</h2>
            <form method="post" class="space-y-4">
                <div>
                    <label class="block mb-1 text-sm text-gray-300">Kullanıcı Adı</label>
                    <input type="text" name="username" required class="w-full bg-gray-700 border border-gray-600 rounded-lg p-2.5 focus:outline-none focus:border-blue-500">
                </div>
                <div>
                    <label class="block mb-1 text-sm text-gray-300">Şifre</label>
                    <input type="password" name="password" required class="w-full bg-gray-700 border border-gray-600 rounded-lg p-2.5 focus:outline-none focus:border-blue-500">
                </div>
                <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2.5 rounded-lg transition">Kayıt Ol</button>
            </form>
            <p class="mt-4 text-center text-sm text-gray-400">Zaten hesabın var mı? <a href="/login" class="text-blue-400 hover:underline">Giriş Yap</a></p>
        </div>
    </body>
    </html>
    '''

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = c.fetchone()
        conn.close()
        
        if user:
            session['user'] = username
            return redirect(url_for('panel'))
        else:
            return "Hatalı giriş."

    return '''
    <!DOCTYPE html>
    <html class="dark">
    <head>
        <meta charset="UTF-8">
        <script src="https://cdn.tailwindcss.com"></script>
        <title>Giriş Yap</title>
    </head>
    <body class="bg-gray-900 text-white flex items-center justify-center min-h-screen">
        <div class="bg-gray-800 p-8 rounded-xl shadow-lg w-full max-w-md border border-gray-700">
            <h2 class="text-2xl font-bold mb-6 text-center">Sistem Girişi</h2>
            <form method="post" class="space-y-4">
                <div>
                    <label class="block mb-1 text-sm text-gray-300">Kullanıcı Adı</label>
                    <input type="text" name="username" required class="w-full bg-gray-700 border border-gray-600 rounded-lg p-2.5 focus:outline-none focus:border-blue-500">
                </div>
                <div>
                    <label class="block mb-1 text-sm text-gray-300">Şifre</label>
                    <input type="password" name="password" required class="w-full bg-gray-700 border border-gray-600 rounded-lg p-2.5 focus:outline-none focus:border-blue-500">
                </div>
                <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2.5 rounded-lg transition">Giriş Yap</button>
            </form>
            <p class="mt-4 text-center text-sm text-gray-400">Henüz hesabın yok mu? <a href="/register" class="text-blue-400 hover:underline">Kayıt Ol</a></p>
        </div>
    </body>
    </html>
    '''

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'user' not in session:
        return redirect(url_for('login'))
        
    if 'file' not in request.files:
        return redirect(url_for('panel'))
        
    file = request.files['file']
    if file.filename == '':
        return redirect(url_for('panel'))
        
    if file:
        ext = os.path.splitext(file.filename)[1]
        unique_filename = str(uuid.uuid4()) + ext
        filepath = os.path.join(UPLOAD_FOLDER, unique_filename)
        file.save(filepath)
        
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        c.execute("INSERT INTO photos (username, filename) VALUES (?, ?)", (session['user'], unique_filename))
        conn.commit()
        conn.close()
        
    return redirect(url_for('panel'))

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route('/panel')
def panel():
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute("SELECT filename, username, uploaded_at FROM photos ORDER BY uploaded_at DESC")
    photos = c.fetchall()
    conn.close()
    
    photo_cards_html = ""
    for photo in photos:
        fname, uploader, time = photo
        photo_cards_html += f'''
        <div class="bg-gray-800 rounded-lg overflow-hidden border border-gray-700 shadow-lg">
            <img src="/uploads/{fname}" alt="Fotoğraf" class="w-full h-48 object-cover">
            <div class="p-4 bg-gray-900/60">
                <p class="text-xs text-gray-400">Yükleyen: <span class="text-gray-200">{uploader}</span></p>
                <p class="text-[10px] text-gray-500 mt-1">{time}</p>
            </div>
        </div>
        '''
        
    return f'''
    <!DOCTYPE html>
    <html class="dark">
    <head>
        <meta charset="UTF-8">
        <script src="https://cdn.tailwindcss.com"></script>
        <title>Fotoğraf Galerisi</title>
        <style>
            .card {{ background-color: rgba(31, 41, 55, 0.7); backdrop-filter: blur(10px); }}
        </style>
    </head>
    <body class="bg-gray-950 text-gray-100 min-h-screen">
        <nav class="border-b border-gray-800 bg-gray-900/50 p-4 sticky top-0 z-50 backdrop-blur-md">
            <div class="max-w-7xl mx-auto flex justify-between items-center">
                <div class="flex items-center space-x-3">
                    <div class="w-3 h-3 rounded-full bg-emerald-500"></div>
                    <span class="font-bold text-lg">FOTOĞRAF GALERİSİ</span>
                </div>
                <div class="flex items-center space-x-4">
                    <span class="text-sm text-gray-400">Kullanıcı: <strong class="text-white">{session['user']}</strong></span>
                    <a href="/logout" class="bg-red-600/20 hover:bg-red-600/30 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg text-sm transition">Çıkış Yap</a>
                </div>
            </div>
        </nav>

        <main class="max-w-7xl mx-auto p-6 space-y-8">
            <div class="card p-6 rounded-xl border border-gray-800 shadow-xl">
                <h3 class="text-lg font-semibold mb-4 text-gray-200">Fotoğraf Yükle</h3>
                <form action="/upload" method="post" enctype="multipart/form-data" class="flex gap-4 items-center">
                    <input type="file" name="file" accept="image/*" required class="block w-full text-sm text-gray-400 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-600 file:text-white hover:file:bg-blue-500 cursor-pointer">
                    <button type="submit" class="bg-emerald-600 hover:bg-emerald-500 text-white font-bold px-6 py-2 rounded-lg transition shrink-0">Yükle</button>
                </form>
            </div>

            <div>
                <h3 class="text-lg font-semibold mb-4 text-gray-200">Fotoğraf Akışı</h3>
                <div class="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-6">
                    {photo_cards_html}
                </div>
            </div>
        </main>
    </body>
    </html>
    '''

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
