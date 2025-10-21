from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import config

app = Flask(__name__)
app.config.from_object(config)
app.secret_key = config.SECRET_KEY

db = SQLAlchemy(app)

# -----------------------------
# MODELS
# -----------------------------
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Registration(db.Model):
    __tablename__ = 'registrations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    full_name = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(50))
    ticket_type = db.Column(db.String(50), nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    user = db.relationship('User', backref=db.backref('registrations', lazy=True))


# -----------------------------
# WEB ROUTES (HTML pages)
# -----------------------------
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('event_form'))
    return render_template('index.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']

        if not username or not email or not password:
            flash('Please fill all fields', 'warning')
            return redirect(url_for('signup'))

        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash('Username or email already exists', 'danger')
            return redirect(url_for('signup'))

        u = User(username=username, email=email)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        flash('Account created. Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email_or_username = request.form['email_or_username'].strip()
        password = request.form['password']

        user = User.query.filter((User.email == email_or_username) | (User.username == email_or_username)).first()
        if not user or not user.check_password(password):
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))

        session['user_id'] = user.id
        session['username'] = user.username
        flash('Logged in successfully', 'success')
        return redirect(url_for('event_form'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out', 'info')
    return redirect(url_for('index'))


@app.route('/register', methods=['GET', 'POST'])
def event_form():
    if 'user_id' not in session:
        flash('Please log in to register for the event', 'warning')
        return redirect(url_for('login'))

    if request.method == 'POST':
        full_name = request.form['full_name'].strip()
        phone = request.form.get('phone', '').strip()
        ticket_type = request.form['ticket_type']
        notes = request.form.get('notes', '').strip()

        if not full_name or not ticket_type:
            flash('Full name and ticket type required', 'warning')
            return redirect(url_for('event_form'))

        reg = Registration(
            user_id=session['user_id'],
            full_name=full_name,
            phone=phone,
            ticket_type=ticket_type,
            notes=notes
        )
        db.session.add(reg)
        db.session.commit()
        return redirect(url_for('success', reg_id=reg.id))

    return render_template('event_form.html')


@app.route('/success/<int:reg_id>')
def success(reg_id):
    reg = Registration.query.get_or_404(reg_id)
    if 'user_id' not in session or session['user_id'] != reg.user_id:
        flash('Not authorized to view this registration', 'danger')
        return redirect(url_for('index'))
    return render_template('success.html', reg=reg)


# -----------------------------
# API ROUTES (for Postman)
# -----------------------------
@app.route('/api/signup', methods=['POST'])
def api_signup():
    data = request.get_json()
    username = data.get('username', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not username or not email or not password:
        return jsonify({'error': 'All fields are required'}), 400

    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({'error': 'Username or email already exists'}), 400

    u = User(username=username, email=email)
    u.set_password(password)
    db.session.add(u)
    db.session.commit()

    return jsonify({'message': 'User registered successfully', 'user_id': u.id}), 201


@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    email_or_username = data.get('email_or_username', '').strip()
    password = data.get('password', '')

    user = User.query.filter((User.email == email_or_username) | (User.username == email_or_username)).first()
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid credentials'}), 401

    return jsonify({'message': 'Login successful', 'user_id': user.id, 'username': user.username}), 200


@app.route('/api/register_event', methods=['POST'])
def api_register_event():
    data = request.get_json()
    user_id = data.get('user_id')
    full_name = data.get('full_name', '').strip()
    phone = data.get('phone', '').strip()
    ticket_type = data.get('ticket_type', '').strip()
    notes = data.get('notes', '').strip()

    if not user_id or not full_name or not ticket_type:
        return jsonify({'error': 'Missing required fields'}), 400

    reg = Registration(user_id=user_id, full_name=full_name, phone=phone, ticket_type=ticket_type, notes=notes)
    db.session.add(reg)
    db.session.commit()

    return jsonify({'message': 'Event registration successful', 'registration_id': reg.id}), 201


@app.route('/api/registrations', methods=['GET'])
def api_get_registrations():
    regs = Registration.query.all()
    result = []
    for r in regs:
        result.append({
            'id': r.id,
            'user_id': r.user_id,
            'full_name': r.full_name,
            'phone': r.phone,
            'ticket_type': r.ticket_type,
            'notes': r.notes,
            'created_at': r.created_at.strftime('%Y-%m-%d %H:%M:%S')
        })
    return jsonify(result), 200


# -----------------------------
# RUN APP
# -----------------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
