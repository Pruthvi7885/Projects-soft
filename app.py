import os
import numpy as np
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
from datetime import datetime
import random

# --- AI IMPORTS ---
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- FILE UPLOAD CONFIG ---
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# --- EMAIL CONFIG ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'kittureddy7885@gmail.com'  # <--- REPLACE WITH YOUR GMAIL
app.config['MAIL_PASSWORD'] = 'ayzg ffya clnc nujx'   # <--- YOUR APP PASSWORD
mail = Mail(app)

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- MODELS ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(120), nullable=False)
    password = db.Column(db.String(150), nullable=False)
    full_name = db.Column(db.String(150))
    job_title = db.Column(db.String(100))
    income = db.Column(db.Float, default=0.0)
    
    account = db.relationship('Account', backref='owner', uselist=False, lazy=True)
    loans = db.relationship('Loan', backref='applicant', lazy=True)

class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    account_number = db.Column(db.String(30), nullable=False)
    ifsc = db.Column(db.String(20), nullable=False)
    balance = db.Column(db.Float, default=0.0)
    transactions = db.relationship('Transaction', backref='account', lazy=True)

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="Pending") 
    reason = db.Column(db.String(200))
    itr_filename = db.Column(db.String(200))
    applied_score = db.Column(db.Integer)
    ai_confidence = db.Column(db.Float) # New: Store AI Confidence %
    date = db.Column(db.DateTime, default=datetime.utcnow)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey('account.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    type = db.Column(db.String(10), nullable=False)
    description = db.Column(db.String(100), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)

# --- AI ENGINE (TRAINING & PREDICTION) ---
scaler = StandardScaler()
clf = MLPClassifier(hidden_layer_sizes=(10, 5), max_iter=1000, random_state=1)

def train_ai_model():
    """
    Trains a Neural Network on dummy banking data.
    Features: [Monthly Income, Loan Amount, Credit Score]
    Labels:   [0 = Reject, 1 = Approve]
    """
    # X = [Income, Loan, Score]
    X_train = [
        [20000, 500000, 600],  # Low Income, High Loan, Low Score -> Reject
        [80000, 200000, 750],  # High Income, Low Loan, High Score -> Approve
        [30000, 50000, 650],   # Mid Income, Low Loan, Mid Score -> Approve
        [15000, 100000, 500],  # Low Income, Mid Loan, Bad Score -> Reject
        [100000, 5000000, 800],# High Income, Huge Loan, Good Score -> Approve
        [40000, 300000, 550],  # Mid Income, High Loan, Bad Score -> Reject
        [60000, 100000, 720],  # Good Income, Low Loan, Good Score -> Approve
        [25000, 20000, 350],   # Low Income, Tiny Loan, Terrible Score -> Reject
    ]
    y_train = [0, 1, 1, 0, 1, 0, 1, 0] # 0=Reject, 1=Approve

    # Scale data (Neural Networks need scaled data)
    scaler.fit(X_train)
    X_scaled = scaler.transform(X_train)
    
    # Train the ANN
    clf.fit(X_scaled, y_train)
    print("✅ AI Neural Network Trained Successfully!")

# Run training immediately when app starts
train_ai_model()

def predict_loan_approval(income, loan_amount, score):
    """
    Uses the trained ANN to predict loan approval.
    Returns: (Prediction_Label, Confidence_Probability)
    """
    features = np.array([[income, loan_amount, score]])
    features_scaled = scaler.transform(features)
    
    prediction = clf.predict(features_scaled)[0] # 0 or 1
    probability = clf.predict_proba(features_scaled)[0][prediction] # e.g., 0.95
    
    return prediction, round(probability * 100, 2)

# --- HELPER FUNCTIONS ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def calculate_dynamic_score(user):
    score = 750 
    repaid_loans = Loan.query.filter_by(user_id=user.id, status='Repaid').count()
    rejected_loans = Loan.query.filter_by(user_id=user.id, status='Rejected').count()
    score += (repaid_loans * 50)
    score -= (rejected_loans * 20)
    return max(300, min(900, score))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- ROUTES ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        raw_username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')
        full_name = request.form.get('full_name')
        job_title = request.form.get('job_title')
        
        if not raw_username:
            flash("Username is required", "danger")
            return render_template('register.html')
            
        username = raw_username.strip()
        income = float(request.form.get('income'))
        
        if User.query.filter_by(username=username).first():
            flash('Username taken', 'danger')
            return redirect(url_for('register'))
        
        new_user = User(username=username, password=password, email=email, 
                        full_name=full_name, job_title=job_title, income=income)
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful!', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        raw_username = request.form.get('username')
        password = request.form.get('password')
        
        if not raw_username:
            flash('Error: Please enter a username.', 'danger')
            return render_template('login.html')

        username = raw_username.strip()
        user = User.query.filter_by(username=username).first()
        
        if user and user.password == password:
            otp = random.randint(1000, 9999)
            session['otp'] = otp
            session['temp_user_id'] = user.id
            try:
                msg = Message('Login OTP', sender=app.config['MAIL_USERNAME'], recipients=[user.email])
                msg.body = f"Your OTP is: {otp}"
                mail.send(msg)
                return render_template('otp.html') 
            except Exception as e:
                print(f"Email Failed: {e}")
                flash(f'DEV MODE: OTP is {otp}', 'warning')
                return render_template('otp.html') 
        else:
            flash('Invalid Credentials', 'danger')
    return render_template('login.html')

@app.route('/verify_otp', methods=['POST'])
def verify_otp():
    if 'temp_user_id' not in session: return redirect(url_for('login'))
    if request.form.get('otp') == str(session.get('otp')):
        user = User.query.get(session['temp_user_id'])
        login_user(user)
        session.pop('otp', None); session.pop('temp_user_id', None)
        return redirect(url_for('dashboard'))
    flash('Invalid OTP', 'danger')
    return render_template('otp.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    account = current_user.account
    credit_score = calculate_dynamic_score(current_user)
    
    txns = []
    my_loans = []
    
    if account:
        txns = Transaction.query.filter_by(account_id=account.id).order_by(Transaction.date.desc()).all()
        my_loans = Loan.query.filter_by(user_id=current_user.id).order_by(Loan.date.desc()).all()
    
    return render_template('dashboard.html', user=current_user, account=account, 
                           transactions=txns, loans=my_loans, credit_score=credit_score)

@app.route('/add_bank', methods=['GET', 'POST'])
@login_required
def add_bank():
    if request.method == 'POST':
        acc_num = request.form.get('account_number')
        ifsc = request.form.get('ifsc')
        opening_bal = 5000.0
        new_acc = Account(user_id=current_user.id, account_number=acc_num, ifsc=ifsc, balance=opening_bal)
        db.session.add(new_acc)
        db.session.commit()
        return redirect(url_for('dashboard'))
    return render_template('add_bank.html')

@app.route('/apply_loan', methods=['GET', 'POST'])
@login_required
def apply_loan():
    if request.method == 'POST':
        loan_type = request.form.get('loan_type')
        amount = float(request.form.get('amount'))
        
        # File Handling
        filename = None
        if 'itr_file' in request.files:
            file = request.files['itr_file']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                if not os.path.exists(app.config['UPLOAD_FOLDER']): os.makedirs(app.config['UPLOAD_FOLDER'])
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        # --- AI DECISION LOGIC ---
        current_score = calculate_dynamic_score(current_user)
        
        # Use ANN Model
        prediction, confidence = predict_loan_approval(current_user.income, amount, current_score)
        
        status = "Rejected"
        reason = f"AI Risk Analysis (Confidence: {confidence}%)"
        
        if prediction == 1:
            status = "Approved"
            reason = f"AI Approved (Confidence: {confidence}%)"
            current_user.account.balance += amount
            txn = Transaction(account_id=current_user.account.id, amount=amount, type="Credit", description=f"{loan_type} Disbursed")
            db.session.add(txn)
        
        new_loan = Loan(user_id=current_user.id, type=loan_type, amount=amount, 
                        status=status, reason=reason, itr_filename=filename, 
                        applied_score=current_score, ai_confidence=confidence) # Save AI score
        
        db.session.add(new_loan)
        db.session.commit()
        
        flash(f'Loan {status}! {reason}', 'success' if status == 'Approved' else 'warning')
        return redirect(url_for('dashboard'))
        
    return render_template('apply.html')

@app.route('/repay/<int:loan_id>')
@login_required
def repay_loan(loan_id):
    loan = Loan.query.get(loan_id)
    if loan and loan.user_id == current_user.id and loan.status == 'Approved':
        if current_user.account.balance >= loan.amount:
            current_user.account.balance -= loan.amount
            loan.status = "Repaid"
            txn = Transaction(account_id=current_user.account.id, amount=loan.amount, type="Debit", description=f"Repayment: Loan #{loan.id}")
            db.session.add(txn)
            db.session.commit()
            flash('Loan Repaid! Score Increased.', 'success')
        else:
            flash('Insufficient Balance.', 'danger')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)