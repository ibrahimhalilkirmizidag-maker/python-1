import sqlite3
import shutil
import psutil
import os
import uuid
from werkzeug.utils import secure_filename
from flask import Flask, request, session, redirect, url_for, jsonify, render_template_string, send_from_directory

app = Flask(__name__)
app.secret_key = 'gizli_anahtar'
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

@app.route('/api/stats')
def api_stats():
    if 'user' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    cpu = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory()
    disk = shutil.disk_usage("/")
    disk_percent = (disk.used / disk.total) * 100
    
    return jsonify({
        'cpu': cpu,
        'ram': memory.percent,
        'ram_used_gb': round(memory.used / (1024**3), 2),
        'ram_total_gb': round(memory.total / (1024**3), 2),
        'disk': round(disk_percent, 1),
        'disk_used_gb': round(disk.used / (1024**3), 2),
        'disk_total_gb': round(disk.total / (1024**3), 2)
    })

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
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <title>Sistem Yönetim Paneli</title>
        <style>
            .card {{ background-color: rgba(31, 41, 55, 0.7); backdrop-filter: blur(10px); }}
        </style>
    </head>
    <body class="bg-gray-950 text-gray-100 min-h-screen">
        <nav class="border-b border-gray-800 bg-gray-900/50 p-4 sticky top-0 z-50 backdrop-blur-md">
            <div class="max-w-7xl mx-auto flex justify-between items-center">
                <div class="flex items-center space-x-3">
                    <div class="w-3 h-3 rounded-full bg-emerald-500 animate-pulse"></div>
                    <span class="font-bold text-lg">SİSTEM PANELİ</span>
                </div>
                <div class="flex items-center space-x-4">
                    <span class="text-sm text-gray-400">Kullanıcı: <strong class="text-white">{session['user']}</strong></span>
                    <a href="/logout" class="bg-red-600/20 hover:bg-red-600/30 text-red-400 border border-red-500/30 px-3 py-1.5 rounded-lg text-sm transition">Çıkış Yap</a>
                </div>
            </div>
        </nav>

        <main class="max-w-7xl mx-auto p-6 space-y-8">
            <!-- Stats overview -->
            <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div class="card p-6 rounded-xl border border-gray-800 shadow-xl">
                    <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-2">CPU Kullanımı</h3>
                    <div class="text-3xl font-bold mb-4" id="cpu-text">%0</div>
                    <canvas id="cpuChart" class="w-full h-32"></canvas>
                </div>

                <div class="card p-6 rounded-xl border border-gray-800 shadow-xl">
                    <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-2">RAM Kullanımı</h3>
                    <div class="text-3xl font-bold mb-4" id="ram-text">%0</div>
                    <canvas id="ramChart" class="w-full h-32"></canvas>
                </div>

                <div class="card p-6 rounded-xl border border-gray-800 shadow-xl flex flex-col justify-between">
                    <div>
                        <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-2">Disk Kullanımı</h3>
                        <div class="text-3xl font-bold mb-2" id="disk-text">%0</div>
                    </div>
                    <div class="w-full bg-gray-800 rounded-full h-4 overflow-hidden border border-gray-700">
                        <div id="disk-bar" class="bg-blue-600 h-full transition-all duration-500" style="width: 0%"></div>
                    </div>
                    <div class="mt-4 text-xs text-gray-400 flex justify-between" id="disk-details">
                        <span>Kullanılan: 0 GB</span>
                        <span>Toplam: 0 GB</span>
                    </div>
                </div>
            </div>

            <!-- Upload Section -->
            <div class="card p-6 rounded-xl border border-gray-800 shadow-xl">
                <h3 class="text-lg font-semibold mb-4 text-gray-200">Fotoğraf Yükle</h3>
                <form action="/upload" method="post" enctype="multipart/form-data" class="flex gap-4 items-center">
                    <input type="file" name="file" accept="image/*" required class="block w-full text-sm text-gray-400 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-600 file:text-white hover:file:bg-blue-500 cursor-pointer">
                    <button type="submit" class="bg-emerald-600 hover:bg-emerald-500 text-white font-bold px-6 py-2 rounded-lg transition shrink-0">Yükle</button>
                </form>
            </div>

            <!-- Gallery -->
            <div>
                <h3 class="text-lg font-semibold mb-4 text-gray-200">Fotoğraf Galerisi</h3>
                <div class="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-6">
                    {photo_cards_html}
                </div>
            </div>
        </main>

        <script>
            const cpuCtx = document.getElementById('cpuChart').getContext('2d');
            const ramCtx = document.getElementById('ramChart').getContext('2d');

            const cpuChart = new Chart(cpuCtx, {{
                type: 'line',
                data: {{
                    labels: new Array(10).fill(''),
                    datasets: [{{
                        label: 'CPU %',
                        data: new Array(10).fill(0),
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        fill: true,
                        tension: 0.4
                    }}]
                }},
                options: {{ responsive: true, maintainAspectRatio: false, scales: {{ y: {{ min: 0, max: 100 }}, x: {{ display: false }} }}, plugins: {{ legend: {{ display: false }} }} }}
            }});

            const ramChart = new Chart(ramCtx, {{
                type: 'line',
                data: {{
                    labels: new Array(10).fill(''),
                    datasets: [{{
                        label: 'RAM %',
                        data: new Array(10).fill(0),
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        fill: true,
                        tension: 0.4
                    }}]
                }},
                options: {{ responsive: true, maintainAspectRatio: false, scales: {{ y: {{ min: 0, max: 100 }}, x: {{ display: false }} }}, plugins: {{ legend: {{ display: false }} }} }}
            }});

            function updateData() {{
                fetch('/api/stats')
                    .then(response => response.json())
                    .then(data => {{
                        document.getElementById('cpu-text').innerText = `%${{data.cpu}}`;
                        document.getElementById('ram-text').innerText = `%${{data.ram}}`;
                        document.getElementById('disk-text').innerText = `%${{data.disk}}`;
                        
                        document.getElementById('disk-bar').style.width = `%${{data.disk}}`;
                        document.getElementById('disk-details').innerHTML = `<span>Kullanılan: ${{data.disk_used_gb}} GB</span><span>Toplam: ${{data.disk_total_gb}} GB</span>`;

                        updateChart(cpuChart, data.cpu);
                        updateChart(ramChart, data.ram);
                    }});
            }}

            function updateChart(chart, newVal) {{
                chart.data.datasets[0].data.push(newVal);
                chart.data.datasets[0].data.shift();
                chart.update();
            }}

            setInterval(updateData, 2000);
            updateData();
        </script>
    </body>
    </html>
    '''

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
