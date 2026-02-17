from flask import Flask, render_template, redirect, url_for, flash, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, FloatField
from wtforms.validators import InputRequired, Length, Email
from werkzeug.security import generate_password_hash, check_password_hash
import datetime

# --- Flask App Configuration ---
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///loan_app.db'
app.config['SECRET_KEY'] = 'yoursecretkey'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- Import Models AFTER initializing db ---
from models import User, Loan

# --- Flask Login Setup ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Routes (Home, Register, Login, etc.) ---
@app.route('/')
def home():
    return render_template('index.html')

# (Other routes will go here later)

if __name__ == '__main__':
    app.run(debug=True)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        username = request.form['username']
        password = request.form['password']

        if User.query.filter_by(username=username).first():
            flash('Username already exists.')
            return redirect(url_for('register'))

        hashed_pw = generate_password_hash(password, method='sha256')
        new_user = User(full_name=full_name, email=email, phone=phone, address=address, username=username, password=hashed_pw)
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials')
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    loans = Loan.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', loans=loans)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/issue_loan', methods=['GET', 'POST'])
@login_required
def issue_loan():
    if request.method == 'POST':
        amount = float(request.form['amount'])
        reason = request.form['reason']
        contacts = request.form['contacts']
        income = request.form['income']

        interest = round(amount * 0.05, 2)
        total = amount + interest

        new_loan = Loan(amount=amount, reason=reason, contacts=contacts, income=income, interest=interest, total_amount=total, user_id=current_user.id)
        db.session.add(new_loan)
        db.session.commit()

        flash(f'Loan issued successfully! You owe ₦{total}')
        return redirect(url_for('dashboard'))
    return render_template('issue_loan.html')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()  # ensures database tables are created
    app.run(debug=True)
# At the bottom of app.py (before app.run)
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
