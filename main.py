import sqlite3
import shutil
import psutil
from flask import Flask, request, session, redirect, url_for, render_template_string

app = Flask(__name__)
app.secret_key = 'gizli_anahtar'

def init_db():
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT)''')
    conn.commit()
    conn.close()

init_db()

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
        <form method="post">
            <input type="text" name="username" placeholder="Kullanıcı Adı" required><br>
            <input type="password" name="password" placeholder="Şifre" required><br>
            <button type="submit">Kayıt Ol</button>
        </form>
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
        <form method="post">
            <input type="text" name="username" placeholder="Kullanıcı Adı" required><br>
            <input type="password" name="password" placeholder="Şifre" required><br>
            <button type="submit">Giriş Yap</button>
        </form>
        <p>Henüz hesabın yok mu? <a href="/register">Kayıt Ol</a></p>
    '''

@app.route('/panel')
def panel():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    cpu = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = shutil.disk_usage("/")
    disk_percent = (disk.used / disk.total) * 100
    
    panel_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Sistem Paneli</title>
        <style>
            body {{ font-family: sans-serif; margin: 20px; background: #f0f2f5; }}
            .card {{ background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
            h2 {{ color: #333; margin-top: 0; }}
            .bar-bg {{ background: #e0e0e0; height: 20px; border-radius: 10px; overflow: hidden; }}
            .bar-fill {{ background: #4caf50; height: 100%; }}
            .nav {{ display: flex; justify-content: space-between; margin-bottom: 20px; }}
        </style>
    </head>
    <body>
        <div class="nav">
            <h1>Hoş geldin, {session['user']}!</h1>
            <a href="/logout">Çıkış Yap</a>
        </div>
        
        <div class="card">
            <h2>CPU Kullanımı</h2>
            <div class="bar-bg"><div class="bar-fill" style="width: {cpu}%;"></div></div>
            <p>%{cpu}</p>
        </div>
        
        <div class="card">
            <h2>RAM Kullanımı</h2>
            <div class="bar-bg"><div class="bar-fill" style="width: {memory.percent}%;"></div></div>
            <p>%{memory.percent} (Kullanılan: {memory.used // (1024**2)} MB / Toplam: {memory.total // (1024**2)} MB)</p>
        </div>

        <div class="card">
            <h2>Disk Kullanımı</h2>
            <div class="bar-bg"><div class="bar-fill" style="width: {disk_percent:.1f}%;"></div></div>
            <p>%{disk_percent:.1f} (Kullanılan: {disk.used // (1024**3)} GB / Toplam: {disk.total // (1024**3)} GB)</p>
        </div>
    </body>
    </html>
    """
    return panel_html

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
