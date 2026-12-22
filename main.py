import os
import psutil
from flask import Flask, render_template, render_template_string, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
# Oturum kararlılığı için anahtar
app.secret_key = os.environ.get("SECRET_KEY", "guvenli_ve_uzun_bir_gizli_anahtar_dizisi_2026")
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_PERMANENT'] = True

# Veritabanı ve Klasör Yapılandırması
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'galeri.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 15 * 1024 * 1024  # 15 MB Sınırı

db = SQLAlchemy(app)

# Yedek giriş şablonu
LOGIN_TEMPLATE = """<!doctype html>
<html lang="tr">
  <head>
    <meta charset="utf-8">
    <title>Giriş Yap</title>
  </head>
  <body>
    <h2>Giriş Yap</h2>
    {% with messages = get_flashed_messages() %}
      {% if messages %}
        <ul>
          {% for msg in messages %}
            <li>{{ msg }}</li>
          {% endfor %}
        </ul>
      {% endif %}
    {% endwith %}
    <form method="post">
      <input type="text" name="username" placeholder="Kullanıcı adı" required>
      <input type="password" name="password" placeholder="Şifre" required>
      <button type="submit">Giriş</button>
    </form>
    <p><a href="{{ url_for('register') }}">Kayıt ol</a></p>
  </body>
</html>"""

# Yedek kayıt şablonu
REGISTER_TEMPLATE = """<!doctype html>
<html lang="tr">
  <head>
    <meta charset="utf-8">
    <title>Kayıt Ol</title>
  </head>
  <body>
    <h2>Hesap Oluştur</h2>
    {% with messages = get_flashed_messages() %}
      {% if messages %}
        <ul>
          {% for msg in messages %}
            <li>{{ msg }}</li>
          {% endfor %}
        </ul>
      {% endif %}
    {% endwith %}
    <form method="post">
      <input type="text" name="username" placeholder="Kullanıcı adı" required>
      <input type="password" name="password" placeholder="Şifre" required>
      <button type="submit">Kayıt Ol</button>
    </form>
    <p><a href="{{ url_for('login') }}">Zaten hesabın var mı? Giriş yap</a></p>
  </body>
</html>"""

# Modeller
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default='user')  # 'user' veya 'admin'

class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(120), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comments = db.relationship('Comment', backref='photo', lazy=True, cascade='all, delete-orphan')

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.String(500), nullable=False)
    photo_id = db.Column(db.Integer, db.ForeignKey('photo.id'), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    author_name = db.Column(db.String(80), nullable=False)

def init_db():
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    db.create_all()
    
    # Yönetici kontrolü ve şifre sıfırlama
    hashed_pw = generate_password_hash('admin1234')
    admin_user = User.query.filter_by(username='admin').first()
    
    if admin_user:
        admin_user.password_hash = hashed_pw
    else:
        admin_user = User(username='admin', password_hash=hashed_pw, role='admin')
        db.session.add(admin_user)
        
    db.session.commit()

# Veritabanı oturumlarını her istek sonunda güvenle temizle
@app.teardown_appcontext
def shutdown_session(exception=None):
    db.session.remove()

with app.app_context():
    try:
        init_db()
    except Exception as exc:
        app.logger.error(f"DB başlatma hatası: {exc}")

def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return None
    return db.session.get(User, user_id)

@app.route('/')
def index():
    current_user = get_current_user()
    if not current_user:
        return redirect(url_for('login'))

    if current_user.role == 'admin':
        photos = Photo.query.all()
    else:
        photos = Photo.query.filter_by(user_id=current_user.id).all()

    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage('/').percent

    return render_template('index.html', photos=photos, user=current_user, cpu=cpu, ram=ram, disk=disk)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password_hash, password):
            session.clear() # Mevcut oturumu temizle ve sıfırdan başla
            session['user_id'] = user.id
            session.modified = True
            return redirect(url_for('index'))

        flash('Geçersiz kullanıcı adı veya şifre.')
        return redirect(url_for('login'))

    login_path = os.path.join(app.root_path, 'templates', 'login.html')
    if os.path.exists(login_path):
        return render_template('login.html')
    return render_template_string(LOGIN_TEMPLATE)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''

        if not username or not password:
            flash('Kullanıcı adı ve şifre zorunludur.')
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash('Bu kullanıcı adı zaten alınmış.')
            return redirect(url_for('register'))

        hashed_pw = generate_password_hash(password)
        new_user = User(username=username, password_hash=hashed_pw, role='user')
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))

    register_path = os.path.join(app.root_path, 'templates', 'register.html')
    if os.path.exists(register_path):
        return render_template('register.html')
    return render_template_string(REGISTER_TEMPLATE)

@app.route('/upload', methods=['POST'])
def upload_file():
    current_user = get_current_user()
    if not current_user:
        return redirect(url_for('login'))

    file = request.files.get('file')
    if not file or not file.filename:
        return redirect(url_for('index'))

    safe_name = secure_filename(file.filename)
    if not safe_name:
        return redirect(url_for('index'))

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], safe_name)
    file.save(filepath)

    new_photo = Photo(filename=safe_name, user_id=current_user.id)
    db.session.add(new_photo)
    db.session.commit()

    return redirect(url_for('index'))

@app.route('/comment/<int:photo_id>', methods=['POST'])
def add_comment(photo_id):
    current_user = get_current_user()
    if not current_user:
        return redirect(url_for('login'))

    content = (request.form.get('content') or '').strip()
    photo = db.session.get(Photo, photo_id)

    if content and photo:
        new_comment = Comment(
            content=content,
            photo_id=photo.id,
            author_id=current_user.id,
            author_name=current_user.username
        )
        db.session.add(new_comment)
        db.session.commit()

    return redirect(url_for('index'))

@app.route('/admin/delete/<int:photo_id>')
def delete_photo(photo_id):
    current_user = get_current_user()
    if not current_user:
        return redirect(url_for('login'))

    if current_user.role != 'admin':
        return redirect(url_for('index'))

    photo = db.session.get(Photo, photo_id)
    if photo:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], photo.filename)
        if os.path.exists(filepath):
            os.remove(filepath)
        db.session.delete(photo)
        db.session.commit()

    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
