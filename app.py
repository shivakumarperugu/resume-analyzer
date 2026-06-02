from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import pdfplumber
import os

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'your_secret_key_here'

# -------------------------
# DATABASE CONFIGURATION
# -------------------------
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password      = db.Column(db.String(200), nullable=False)
    last_ats_score = db.Column(db.Integer, default=0)
    last_skills   = db.Column(db.String(500), default="")

with app.app_context():
    db.create_all()

# -------------------------
# HELPERS
# -------------------------
def extract_text(pdf_file):
    try:
        text = ""
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages:
                text += page.extract_text() or ""
        return text
    except Exception as e:
        print(f"Error extracting PDF: {e}")
        return ""

# -------------------------
# ROUTES
# -------------------------

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/upload-page')
def upload_page():
    return render_template('upload.html')

# ✅ FIXED Register — handles new user AND existing user gracefully
@app.route('/register', methods=['POST'])
def register():
    data     = request.get_json()
    email    = data.get('email')
    password = data.get('password')

    existing = User.query.filter_by(email=email).first()

    if existing:
        # Password matches → treat as login, allow upload to continue
        if check_password_hash(existing.password, password):
            return jsonify({"message": "Login successful", "already_exists": True})
        else:
            # Wrong password for existing account
            return jsonify({"message": "Email already registered with a different password.", "wrong_password": True}), 400

    # New user — create account
    hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
    new_user  = User(email=email, password=hashed_pw)
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message": "Account created successfully!"})

# Login check
@app.route('/login-check', methods=['POST'])
def login_check():
    data     = request.get_json()
    email    = data.get('email')
    password = data.get('password')

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password, password):
        return jsonify({"success": False, "message": "Invalid credentials"}), 401

    return jsonify({
        "success":   True,
        "ats_score": user.last_ats_score,
        "skills":    user.last_skills,
        "email":     user.email
    })

# Upload resume
@app.route('/upload', methods=['POST'])
def upload_resume():
    file  = request.files['resume']
    email = request.form.get('email')

    text = extract_text(file)
    skills_list  = ["python", "java", "sql", "machine learning", "html", "css"]
    found_skills = [skill for skill in skills_list if skill in text.lower()]
    score        = len(found_skills) * 10

    user = User.query.filter_by(email=email).first()
    if user:
        user.last_ats_score = score
        user.last_skills    = ", ".join(found_skills)
        db.session.commit()

    return jsonify({
        "skills":    found_skills,
        "ats_score": score,
        "email":     email
    })

if __name__ == '__main__':
    app.run(debug=True)