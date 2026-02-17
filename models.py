# models.py
from datetime import datetime
from app import db  # ✅ Import db from app.py (not create a new one)

# -----------------------
# User Model
# -----------------------
class User(db.Model):
    __tablename__ = 'users'  # ✅ Changed to plural for clarity
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(30), unique=True, nullable=False)
    address = db.Column(db.String(300), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    id_document = db.Column(db.String(300))      
    id_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    loans = db.relationship('Loan', backref='user', lazy=True)
    savings = db.relationship('Savings', backref='user', uselist=False)
    payments = db.relationship('Payment', backref='user', lazy=True)


# -----------------------
# Loan Model
# -----------------------
class Loan(db.Model):
    __tablename__ = 'loans'  # ✅ Plural and unique table name
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    contacts = db.Column(db.String(255))
    income = db.Column(db.Float)
    interest = db.Column(db.Float)
    total_amount = db.Column(db.Float)
    status = db.Column(db.String(20), default='Pending')
    due_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Foreign key
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    # Relationship
    repayments = db.relationship('Repayment', backref='loan', lazy=True)


# -----------------------
# Repayment Model
# -----------------------
class Repayment(db.Model):
    __tablename__ = 'repayments'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    loan_id = db.Column(db.Integer, db.ForeignKey('loans.id'), nullable=False)
    amount_paid = db.Column(db.Float, nullable=False)
    date_paid = db.Column(db.DateTime, default=datetime.utcnow)
    remaining_balance = db.Column(db.Float, nullable=False)


# -----------------------
# Savings Model (if used)
# -----------------------
class Savings(db.Model):
    __tablename__ = 'savings'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    balance = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
