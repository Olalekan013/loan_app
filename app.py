# app.py — cleaned, single-file G.SAJ Loans
import os
from datetime import datetime, timedelta
from decimal import Decimal
from functools import wraps

from flask import (
    Flask, render_template, redirect, url_for, flash, request, jsonify, abort, send_from_directory
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, login_required, logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import requests
from flask_mail import Mail, Message

# --- config ---
load_dotenv()
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///loan_app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'replace-this-secret')

# Uploads
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Paystack (optional)
PAYSTACK_SECRET = os.getenv('PAYSTACK_SECRET', '')
PAYSTACK_INIT_URL = "https://api.paystack.co/transaction/initialize"
PAYSTACK_VERIFY_URL = "https://api.paystack.co/transaction/verify/{}"

# Mail config (optional)
app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', '')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', '587') or 587)
app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'True') == 'True'
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME', '')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD', '')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER', '')
ADMIN_EMAIL = os.getenv('MAIL_ADMIN', '')

# --- extensions ---
db = SQLAlchemy(app)
mail = Mail(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# -------------------------
# Models (single place)
# -------------------------
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(30), unique=True, nullable=False)
    address = db.Column(db.String(300), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    id_document = db.Column(db.String(300), nullable=True)
    id_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    loans = db.relationship('Loan', backref='user', lazy=True)
    savings = db.relationship('Savings', backref='user', uselist=False)
    payments = db.relationship('Payment', backref='user', lazy=True)

    def verify_password(self, pw):
        return check_password_hash(self.password_hash, pw)

class Loan(db.Model):
    __tablename__ = 'loans'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    base_interest_percent = db.Column(db.Numeric(5,2), default=Decimal('10.0'))
    extra_interest_percent = db.Column(db.Numeric(5,2), default=Decimal('0.0'))
    total_interest = db.Column(db.Numeric(12,2), default=Decimal('0.0'))
    total_due = db.Column(db.Numeric(12,2), default=Decimal('0.0'))
    reason = db.Column(db.String(400))
    contacts = db.Column(db.Text)
    income = db.Column(db.Numeric(12,2))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime, nullable=False)
    paid = db.Column(db.Boolean, default=False)
    paid_at = db.Column(db.DateTime, nullable=True)
    approved = db.Column(db.Boolean, default=False)
    approval_note = db.Column(db.String(400), nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    payments = db.relationship('Payment', backref='loan', lazy=True)

class Savings(db.Model):
    __tablename__ = 'savings'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    balance = db.Column(db.Numeric(12,2), default=Decimal('0.00'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Payment(db.Model):
    __tablename__ = 'payments'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    loan_id = db.Column(db.Integer, db.ForeignKey('loans.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    method = db.Column(db.String(80))
    reference = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(30), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime, nullable=True)

# -------------------------
# Helpers
# -------------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def calculate_overdue_extra_percent(due_date, now=None):
    now = now or datetime.utcnow()
    if now <= due_date:
        return Decimal('0.0')
    delta_days = (now - due_date).days
    ticks = delta_days // 15
    return Decimal(ticks * 5)

def calculate_interest_and_total(principal, base_percent=Decimal('10.0'), extra_percent=Decimal('0.0')):
    principal = Decimal(principal)
    base_amount = (principal * base_percent) / Decimal(100)
    extra_amount = (principal * extra_percent) / Decimal(100)
    total_interest = (base_amount + extra_amount).quantize(Decimal('0.01'))
    total_due = (principal + total_interest).quantize(Decimal('0.01'))
    return total_interest, total_due

def compute_consistency(user):
    loans = user.loans
    if not loans:
        return 0.0
    on_time = 0
    for loan in loans:
        if loan.paid and loan.paid_at and loan.paid_at <= loan.due_date:
            on_time += 1
    return round((on_time / len(loans)) * 100, 2)

def compute_eligibility(user):
    base = Decimal('250000')
    savings_balance = Decimal('0.0')
    if user.savings:
        savings_balance = Decimal(user.savings.balance or 0)
    consistency = Decimal(compute_consistency(user))
    extra_from_savings = savings_balance * Decimal('2.0')
    extra_from_consistency = (consistency / Decimal('100.0')) * base
    max_eligible = (base + extra_from_savings + extra_from_consistency).quantize(Decimal('0.01'))
    return max_eligible

def send_email(subject, recipients, body):
    if not app.config.get('MAIL_USERNAME'):
        app.logger.info("Mail not configured; skipping send_email.")
        return False
    try:
        msg = Message(subject, recipients=[recipients] if isinstance(recipients, str) else recipients)
        msg.body = body
        mail.send(msg)
        return True
    except Exception as e:
        app.logger.exception("Failed to send email: %s", e)
        return False

def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return fn(*a, **kw)
    return wrapper

# inject current time as `now` into templates
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow()}

# -------------------------
# Routes
# -------------------------
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        full_name = request.form.get('full_name','').strip()
        email = request.form.get('email','').strip().lower()
        phone = request.form.get('phone','').strip()
        address = request.form.get('address','').strip()
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        if not all([full_name, email, phone, address, username, password]):
            flash('Please fill all fields', 'warning'); return redirect(url_for('register'))
        if len(password) < 6 or not any(c.isdigit() for c in password) or not any(c.isalpha() for c in password):
            flash('Password must be at least 6 chars and contain letters and numbers.', 'danger'); return redirect(url_for('register'))
        if User.query.filter((User.username==username)|(User.email==email)|(User.phone==phone)).first():
            flash('User exists', 'warning'); return redirect(url_for('register'))
        hashed = generate_password_hash(password)
        u = User(full_name=full_name, email=email, phone=phone, address=address, username=username, password_hash=hashed)
        db.session.add(u)
        db.session.commit()
        # create savings record
        s = Savings(user_id=u.id, balance=Decimal('0.00'))
        db.session.add(s); db.session.commit()
        if ADMIN_EMAIL:
            send_email('New Registration - G.SAJ', ADMIN_EMAIL, f'New user {u.username} registered.')
        send_email('Welcome to G.SAJ Loans', u.email, f'Hello {u.full_name}, welcome to G.SAJ Loans.')
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('username','').strip()
        password = request.form.get('password','')
        user = User.query.filter((User.username==identifier)|(User.email==identifier)|(User.phone==identifier)).first()
        if user and user.verify_password(password):
            login_user(user)
            flash('Logged in', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out', 'info')
    return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    loans = []
    for loan in current_user.loans:
        extra = calculate_overdue_extra_percent(loan.due_date)
        total_interest, total_due = calculate_interest_and_total(loan.amount, loan.base_interest_percent, extra)
        loan.extra_interest_percent = extra
        loan.total_interest = total_interest
        loan.total_due = total_due
        db.session.add(loan)
        loans.append(loan)
    db.session.commit()
    savings_balance = current_user.savings.balance if current_user.savings else Decimal('0.00')
    consistency = compute_consistency(current_user)
    eligibility = compute_eligibility(current_user)
    return render_template('dashboard.html', loans=loans, savings_balance=savings_balance, consistency=consistency, eligibility=eligibility)

@app.route('/issue_loan', methods=['GET','POST'])
@login_required
def issue_loan():
    if request.method == 'POST':
        # optional file upload during loan application
        file = request.files.get('id_file')
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(f"{current_user.id}_{int(datetime.utcnow().timestamp())}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            current_user.id_document = filename
            current_user.id_verified = False
            db.session.add(current_user)
            db.session.commit()

        try:
            amount = Decimal(request.form.get('amount'))
        except:
            flash('Enter a valid amount', 'warning'); return redirect(url_for('issue_loan'))
        reason = request.form.get('reason','').strip()
        contacts = request.form.get('contacts','').strip()
        try:
            income = Decimal(request.form.get('income'))
        except:
            flash('Enter a valid income', 'warning'); return redirect(url_for('issue_loan'))
        existing = Loan.query.filter_by(user_id=current_user.id).count()
        if existing == 0 and not (Decimal('2000') <= amount <= Decimal('250000')):
            flash('First-time loan must be between 2,000 and 250,000.', 'warning'); return redirect(url_for('issue_loan'))
        base_pct = Decimal('10.0')
        extra_pct = Decimal('0.0')
        total_interest, total_due = calculate_interest_and_total(amount, base_pct, extra_pct)
        due_date = datetime.utcnow() + timedelta(days=30)
        loan = Loan(amount=amount, base_interest_percent=base_pct, extra_interest_percent=extra_pct, total_interest=total_interest, total_due=total_due, reason=reason, contacts=contacts, income=income, due_date=due_date, user_id=current_user.id)
        db.session.add(loan); db.session.commit()
        # notify admin
        if ADMIN_EMAIL:
            send_email('New loan application', ADMIN_EMAIL, f'Loan #{loan.id} applied by {current_user.username}')
        send_email('Loan issued (pending approval)', current_user.email, f'Your loan application of ₦{amount} is pending admin approval.')
        flash(f'Loan requested — pending admin approval. Total planned to repay: ₦{total_due}', 'success')
        return redirect(url_for('dashboard'))
    return render_template('issue_loan.html')

@app.route('/loan/<int:loan_id>')
@login_required
def loan_detail(loan_id):
    loan = Loan.query.get_or_404(loan_id)
    if loan.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    extra = calculate_overdue_extra_percent(loan.due_date)
    total_interest, total_due = calculate_interest_and_total(loan.amount, loan.base_interest_percent, extra)
    loan.extra_interest_percent = extra
    loan.total_interest = total_interest
    loan.total_due = total_due
    db.session.commit()
    payments = Payment.query.filter_by(loan_id=loan.id, status='paid').order_by(Payment.created_at.desc()).all()
    return render_template('loan_detail.html', loan=loan, payments=payments)

@app.route('/upload_id', methods=['GET','POST'])
@login_required
def upload_id():
    if request.method == 'POST':
        if 'id_file' not in request.files:
            flash('No file part', 'warning')
            return redirect(url_for('upload_id'))
        file = request.files['id_file']
        if file.filename == '':
            flash('No selected file', 'warning')
            return redirect(url_for('upload_id'))
        if file and allowed_file(file.filename):
            filename = secure_filename(f"{current_user.id}_{int(datetime.utcnow().timestamp())}_{file.filename}")
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            current_user.id_document = filename
            current_user.id_verified = False
            db.session.commit()
            if ADMIN_EMAIL:
                send_email('ID Uploaded', ADMIN_EMAIL, f'User {current_user.username} uploaded ID for verification.')
            send_email('ID Uploaded - G.SAJ Loans', current_user.email, 'We received your ID. Admin will verify it before loan approval.')
            flash('ID uploaded. Admin will verify soon.', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid file type. Allowed: png,jpg,jpeg,pdf', 'danger')
            return redirect(url_for('upload_id'))
    return render_template('upload_id.html')

@app.route('/deposit', methods=['GET','POST'])
@login_required
def deposit():
    if request.method == 'POST':
        try:
            amt = Decimal(request.form.get('amount'))
        except:
            flash('Enter valid amount', 'warning'); return redirect(url_for('deposit'))
        s = current_user.savings
        if not s:
            s = Savings(user_id=current_user.id, balance=amt)
            db.session.add(s)
        else:
            s.balance = Decimal(s.balance) + amt
        pay = Payment(user_id=current_user.id, amount=amt, method='manual', status='paid', paid_at=datetime.utcnow())
        db.session.add(pay); db.session.commit()
        flash(f'Deposited ₦{amt}', 'success')
        return redirect(url_for('dashboard'))
    return render_template('deposit.html')

@app.route('/pay/<int:loan_id>', methods=['GET','POST'])
@login_required
def pay_loan(loan_id):
    loan = Loan.query.get_or_404(loan_id)
    if loan.user_id != current_user.id:
        abort(403)
    if request.method == 'POST':
        method = request.form.get('method')
        try:
            amount = Decimal(request.form.get('amount'))
        except:
            flash('Enter valid amount', 'warning'); return redirect(url_for('pay_loan', loan_id=loan.id))
        if method == 'manual':
            pay = Payment(loan_id=loan.id, user_id=current_user.id, amount=amount, method='manual', status='paid', paid_at=datetime.utcnow())
            db.session.add(pay)
            total_paid = sum([Decimal(p.amount) for p in loan.payments if p.status=='paid'] or []) + amount
            if total_paid >= Decimal(loan.total_due):
                loan.paid = True
                loan.paid_at = datetime.utcnow()
            db.session.commit()
            flash('Payment recorded', 'success')
            send_email('Payment received', current_user.email, f'Payment of ₦{amount} recorded for loan #{loan.id}.')
            return redirect(url_for('loan_detail', loan_id=loan.id))
        elif method == 'paystack':
            if not PAYSTACK_SECRET:
                flash('Paystack not configured on server.', 'danger'); return redirect(url_for('loan_detail', loan_id=loan.id))
            init_amount_kobo = int(amount * 100)
            init_payload = {"email": current_user.email, "amount": init_amount_kobo, "metadata": {"loan_id": loan.id, "user_id": current_user.id}}
            headers = {"Authorization": f"Bearer {PAYSTACK_SECRET}"}
            r = requests.post(PAYSTACK_INIT_URL, json=init_payload, headers=headers)
            if r.status_code >= 400:
                app.logger.error("Paystack init failed: %s", r.text)
                flash('Payment provider error', 'danger'); return redirect(url_for('loan_detail', loan_id=loan.id))
            data = r.json().get('data')
            pay = Payment(loan_id=loan.id, user_id=current_user.id, amount=amount, method='paystack', reference=data.get('reference'), status='pending')
            db.session.add(pay); db.session.commit()
            return redirect(data.get('authorization_url'))
    return render_template('pay.html', loan=loan)

@app.route('/webhook/paystack', methods=['POST'])
def paystack_webhook():
    payload = request.get_json() or {}
    event = payload.get('event')
    if event in ('charge.success','payment.success'):
        ref = payload.get('data', {}).get('reference')
        if not ref:
            return jsonify({'status':'ignored'}), 200
        pay = Payment.query.filter_by(reference=ref).first()
        if pay and pay.status != 'paid':
            pay.status = 'paid'; pay.paid_at = datetime.utcnow()
            if pay.loan_id:
                loan = Loan.query.get(pay.loan_id)
                total_paid = sum([Decimal(p.amount) for p in loan.payments if p.status=='paid']) + Decimal(pay.amount)
                if total_paid >= loan.total_due:
                    loan.paid = True; loan.paid_at = datetime.utcnow()
                    send_email('Loan fully paid', loan.user.email, f'Loan #{loan.id} marked paid.')
            db.session.commit()
    return jsonify({'status':'ok'}), 200

@app.route('/loan_calculator', methods=['GET','POST'])
@login_required
def loan_calculator():
    result = None
    if request.method == 'POST':
        try:
            amt = Decimal(request.form.get('amount'))
            days = int(request.form.get('days', 30))
        except:
            flash('Enter valid values', 'warning'); return redirect(url_for('loan_calculator'))
        base_pct = Decimal('10.0') * Decimal(days) / Decimal(30)
        total_interest, total_due = calculate_interest_and_total(amt, base_pct, Decimal('0.0'))
        result = {'principal': amt, 'interest': total_interest, 'total_due': total_due, 'days': days}
    return render_template('loan_calculator.html', result=result)

@app.route('/admin')
@login_required
@admin_required
def admin_panel():
    users = User.query.order_by(User.created_at.desc()).all()
    loans = Loan.query.order_by(Loan.created_at.desc()).all()
    return render_template('admin.html', users=users, loans=loans)

@app.route('/admin/approve_loan/<int:loan_id>', methods=['POST'])
@login_required
@admin_required
def admin_approve_loan(loan_id):
    loan = Loan.query.get_or_404(loan_id)
    action = request.form.get('action')
    note = request.form.get('note','').strip() if request.form.get('note') else ''
    if action == 'approve':
        user = loan.user
        if not user.id_verified:
            flash('Cannot approve: user ID not verified.', 'danger'); return redirect(url_for('admin_panel'))
        loan.approved = True
        loan.approval_note = note or 'Approved by admin'
        if not user.savings:
            user.savings = Savings(user_id=user.id, balance=Decimal('0.00'))
            db.session.add(user.savings)
        # optionally update savings/disburse
        user.savings.balance = Decimal(user.savings.balance) + Decimal(loan.total_due)
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            app.logger.exception("DB commit failed during approve: %s", e)
            flash('Database error', 'danger')
            return redirect(url_for('admin_panel'))
        if ADMIN_EMAIL:
            send_email('Loan Approved', user.email, f'Your loan #{loan.id} has been approved and disbursed.')
        flash(f'Loan #{loan.id} approved and disbursed.', 'success')
    else:
        loan.approved = False
        loan.approval_note = note or 'Rejected by admin'
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            app.logger.exception("DB commit failed during reject: %s", e)
            flash('Database error', 'danger')
            return redirect(url_for('admin_panel'))
        send_email('Loan Rejected', loan.user.email, f'Your loan #{loan.id} was rejected. Note: {note}')
        flash(f'Loan #{loan.id} rejected.', 'info')
    return redirect(url_for('admin_panel'))

@app.route('/admin/verify_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_verify_user(user_id):
    user = User.query.get_or_404(user_id)
    action = request.form.get('action')
    if action == 'verify':
        user.id_verified = True
        db.session.commit()
        send_email('ID Verified - G.SAJ Loans', user.email, 'Your ID has been verified by admin. You can now receive loan approvals.')
        flash(f'User {user.username} verified.', 'success')
    else:
        user.id_verified = False
        db.session.commit()
        flash(f'User {user.username} marked unverified.', 'info')
    return redirect(url_for('admin_panel'))

# expose uploads via static route (development)
@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Run block
if __name__ == '__main__':
    # create DB if missing
    with app.app_context():
        db.create_all()
    app.run(debug=True)
