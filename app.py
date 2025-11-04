import os
from flask import Flask, render_template, redirect, url_for, request, flash, send_from_directory, abort
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.utils import secure_filename
import datetime

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif'}

app = Flask(__name__)
# Use env var for secret and DB in production; defaults for local dev
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET', 'supersecretkey-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///' + os.path.join(BASE_DIR, 'blog.db'))
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024  # 4 MB

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(300), nullable=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date_posted = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    author = db.relationship('User', backref='posts')


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT


@app.route('/')
def index():
    try:
        page = int(request.args.get('page', 1))
    except ValueError:
        page = 1
    per_page = 5
    pagination = Post.query.order_by(Post.date_posted.desc()).paginate(page=page, per_page=per_page, error_out=False)
    posts = pagination.items
    return render_template('index.html', posts=posts, pagination=pagination)

@app.route('/search')
def search():
    query = request.args.get('q', '').strip()
    if not query:
        flash('Masukkan kata kunci pencarian.', 'info')
        return redirect(url_for('index'))
    
    results = Post.query.filter(
        Post.title.ilike(f'%{query}%') | Post.content.ilike(f'%{query}%')
    ).order_by(Post.date_posted.desc()).all()

    return render_template('search_results.html', query=query, results=results)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        if not username or not password:
            flash('Isi username & password', 'danger')
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash('Username sudah digunakan!', 'danger')
            return redirect(url_for('register'))

        pw_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        # first user becomes admin for convenience
        is_admin = (User.query.count() == 0)
        new_user = User(username=username, password=pw_hash, is_admin=is_admin)
        db.session.add(new_user)
        db.session.commit()
        flash('Registrasi berhasil! Silakan login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            # tambahkan opsi remember
            remember = 'remember' in request.form
            login_user(user, remember=remember)
            flash('Login sukses!', 'success')
            return redirect(url_for('index'))
        flash('Username atau password salah!', 'danger')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logout berhasil!', 'info')
    return redirect(url_for('login'))


@app.route('/add', methods=['GET', 'POST'])
@login_required
def add_post():
    if request.method == 'POST':
        title = request.form.get('title','').strip()
        content = request.form.get('content','').strip()
        image_file = request.files.get('image')
        image_filename = None

        if not title or not content:
            flash('Judul dan isi tidak boleh kosong', 'danger')
            return redirect(url_for('add_post'))

        if image_file and image_file.filename != '':
            if allowed_file(image_file.filename):
                filename = secure_filename(image_file.filename)
                name, ext = os.path.splitext(filename)
                uniq = f"{name}_{int(datetime.datetime.utcnow().timestamp())}{ext}"
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], uniq)
                image_file.save(image_path)
                image_filename = uniq
            else:
                flash('Tipe file tidak diizinkan', 'danger')
                return redirect(url_for('add_post'))

        new_post = Post(title=title, content=content, image=image_filename, author_id=current_user.id)
        db.session.add(new_post)
        db.session.commit()
        flash('Postingan berhasil ditambahkan!', 'success')
        return redirect(url_for('index'))

    return render_template('add_post.html')


@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_post(id):
    post = Post.query.get_or_404(id)
    if post.author_id != current_user.id and not current_user.is_admin:
        flash('Kamu tidak punya izin untuk mengedit postingan ini', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        title = request.form.get('title','').strip()
        content = request.form.get('content','').strip()
        image_file = request.files.get('image')

        if not title or not content:
            flash('Judul dan isi tidak boleh kosong', 'danger')
            return redirect(url_for('edit_post', id=id))

        if image_file and image_file.filename != '':
            if allowed_file(image_file.filename):
                # remove old image if present
                if post.image:
                    try:
                        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], post.image))
                    except Exception:
                        pass
                filename = secure_filename(image_file.filename)
                name, ext = os.path.splitext(filename)
                uniq = f"{name}_{int(datetime.datetime.utcnow().timestamp())}{ext}"
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], uniq)
                image_file.save(image_path)
                post.image = uniq
            else:
                flash('Tipe file tidak diizinkan', 'danger')
                return redirect(url_for('edit_post', id=id))

        post.title = title
        post.content = content
        db.session.commit()
        flash('Postingan berhasil diperbarui!', 'success')
        return redirect(url_for('index'))

    return render_template('edit_post.html', post=post)


@app.route('/delete/<int:id>')
@login_required
def delete_post(id):
    post = Post.query.get_or_404(id)
    if post.author_id != current_user.id and not current_user.is_admin:
        flash('Kamu tidak bisa menghapus postingan ini!', 'danger')
        return redirect(url_for('index'))

    if post.image:
        try:
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], post.image))
        except Exception:
            pass

    db.session.delete(post)
    db.session.commit()
    flash('Postingan berhasil dihapus.', 'info')
    return redirect(request.referrer or url_for('index'))


@app.route('/user/<username>')
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    try:
        page = int(request.args.get('page', 1))
    except ValueError:
        page = 1
    per_page = 5
    pagination = Post.query.filter_by(author_id=user.id).order_by(Post.date_posted.desc()).paginate(page=page, per_page=per_page, error_out=False)
    posts = pagination.items
    return render_template('profile.html', profile_user=user, posts=posts, pagination=pagination)


@app.route('/admin')
@login_required
def admin_panel():
    if not current_user.is_admin:
        abort(403)
    try:
        page = int(request.args.get('page', 1))
    except ValueError:
        page = 1
    per_page = 10
    pagination = Post.query.order_by(Post.date_posted.desc()).paginate(page=page, per_page=per_page, error_out=False)
    posts = pagination.items
    users = User.query.order_by(User.username).all()
    return render_template('admin.html', posts=posts, users=users, pagination=pagination)


@app.route('/promote/<int:user_id>')
@login_required
def promote(user_id):
    if not current_user.is_admin:
        abort(403)
    user = User.query.get_or_404(user_id)
    user.is_admin = True
    db.session.commit()
    flash(f'Pengguna {user.username} telah di-promote menjadi admin', 'success')
    return redirect(url_for('admin_panel'))


@app.route('/uploads/<filename>')
def uploads(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
app.run(host='0.0.0.0', port=5000, debug=True)

