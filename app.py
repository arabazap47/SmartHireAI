from flask import Flask, render_template, request, redirect, session, send_from_directory
from parser import extract_text
from roles import roles
from scorer import analyze_resume
from scorer import calculate_ats_score
import os
import sqlite3
import uuid

app = Flask(__name__)
app.secret_key = "secret123"
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def init_db():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS resumes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT,
        filename TEXT,
        original_name TEXT,   -- ✅ ADD HERE
        role TEXT,
        score INTEGER,
        status TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

    conn.commit()
    conn.close()

init_db()

# routes
@app.route('/')
def home():
    return render_template("index.html")

@app.route('/login', methods=['GET','POST'])
def login():
    error = None

    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password'].strip()
        print("EMAIL:", email)
        print("PASSWORD:", password)

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email=? AND password=?", (email,password))
        user = cur.fetchone()
        print("USER:", user)
        conn.close()
        
        if user:
            session['user'] = user[2]   # email
            session['name'] = user[1]   # name
            return redirect('/dashboard')
        else:
            error = "Invalid email or password"

    return render_template('login.html', error=error)

@app.route('/signup', methods=['GET','POST'])
def signup():
    error = None

    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip()
        password = request.form['password'].strip()

        conn = sqlite3.connect("database.db")
        cur = conn.cursor()
        if len(password) < 8:
            error = "Password must be at least 8 characters"
            return render_template('signup.html', error=error)
        try:
            cur.execute(
                "INSERT INTO users(name,email,password) VALUES(?,?,?)",
                (name, email, password)
            )
            conn.commit()

            print("USER INSERTED!")  # debug
            cur.execute("SELECT * FROM users")
            print("DB DATA:", cur.fetchall())

            conn.close()

            return redirect('/login')   # 🔥 IMPORTANT

        except sqlite3.IntegrityError:
            error = "User already exists"
            conn.close()

    return render_template('signup.html', error=error)

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')
    print("SESSION USER:", session['user'])

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    # 🔥 Get user history
    cur.execute("""
    SELECT original_name, role, score, status, created_at
    FROM resumes
    WHERE user_email=?
    ORDER BY id DESC
    """, (session['user'],))

    history = cur.fetchall()

    # 🔥 Calculate stats
    scores = [row[2] for row in history]

    total_uploads = len(scores)
    avg_score = int(sum(scores)/len(scores)) if scores else 0
    best_score = max(scores) if scores else 0

    conn.close()

    return render_template(
        "dashboard.html",
        history=history,
        total_uploads=total_uploads,
        avg_score=avg_score,
        best_score=best_score
    )


@app.route('/analysis')
def analysis_page():
    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
    SELECT id, original_name, role, score, status, created_at
    FROM resumes
    WHERE user_email=?
    ORDER BY id DESC
    """, (session['user'],))

    history = cur.fetchall()
    conn.close()

    return render_template("analysis.html", history=history)

@app.route('/result/<int:id>')
def view_result(id):
    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
    SELECT original_name, role, score, status
    FROM resumes
    WHERE id=? AND user_email=?
    """, (id, session['user']))

    data = cur.fetchone()
    conn.close()

    if not data:
        return "Not Found"

    return render_template("result.html",
                           filename=data[0],
                           role=data[1],
                           score=data[2],
                           status=data[3])



@app.route('/partial/<page>')
def load_partial(page):
    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    if page == "dashboard":
        cur.execute("""
        SELECT original_name, role, score, status, created_at
        FROM resumes
        WHERE user_email=?
        ORDER BY id DESC
        """, (session['user'],))

        history = cur.fetchall()

        scores = [row[2] for row in history]

        total_uploads = len(scores)
        avg_score = int(sum(scores)/len(scores)) if scores else 0
        best_score = max(scores) if scores else 0

        conn.close()

        return render_template(
            "partials/dashboard.html",   # ✅ IMPORTANT
            history=history,
            total_uploads=total_uploads,
            avg_score=avg_score,
            best_score=best_score
        )

    elif page == "analysis":
        cur.execute("""
        SELECT id, original_name, role, score, status, created_at
        FROM resumes
        WHERE user_email=?
        ORDER BY id DESC
        """, (session['user'],))

        history = cur.fetchall()
        conn.close()

        return render_template("partials/analysis.html", history=history)

    elif page == "skill":
        conn.close()
        return render_template("partials/skill.html")

    elif page == "jobs":
        conn.close()
        return render_template("partials/jobs.html")

    elif page == "profile":
        cur.execute("SELECT name, email FROM users WHERE email=?", (session['user'],))
        user = cur.fetchone()

        if not user:
            name = "User"
            email = session['user']
        else:
            name = user[0]
            email = user[1]

        cur.execute("""
        SELECT COUNT(*), AVG(score), MAX(score)
        FROM resumes
        WHERE user_email=?
        """, (session['user'],))

        stats = cur.fetchone()

        total = stats[0] or 0
        avg = int(stats[1]) if stats[1] else 0
        best = stats[2] or 0

        conn.close()

        return render_template(
            "partials/profile.html",
            name=name,
            email=email,
            total=total,
            avg=avg,
            best=best
        )

    conn.close()
    return "Not Found"


@app.route('/partial/skill', methods=['GET', 'POST'])
def skill_matcher():
    if 'user' not in session:
        return redirect('/login')

    matched = []
    missing = []
    role = None
    coverage = 0

    if request.method == 'POST':
        role = request.form['role'].strip().lower()

        # 🔥 Get role skills
        role_skills = roles.get(role, [])

        # 🔥 Get latest uploaded resume
        conn = sqlite3.connect("database.db")
        cur = conn.cursor()

        cur.execute("""
        SELECT filename FROM resumes
        WHERE user_email=?
        ORDER BY id DESC LIMIT 1
        """, (session['user'],))

        file = cur.fetchone()
        conn.close()

        if file:
            filepath = os.path.join(UPLOAD_FOLDER, file[0])
            text = extract_text(filepath)

            import re

            # 🔥 Match skills
            for skill in role_skills:
                if re.search(r'\b' + re.escape(skill) + r'\b', text):
                    matched.append(skill)
                else:
                    missing.append(skill)

            # 🔥 Coverage %
            total = len(matched) + len(missing)
            coverage = int((len(matched) / total) * 100) if total else 0

    return render_template(
        "partials/skill.html",
        matched=matched,
        missing=missing,
        role=role,
        coverage=coverage
    )
    
    
# jobs discovery
@app.route('/partial/jobs')
def job_discovery():
    if 'user' not in session:
        return redirect('/login')

    import re

    jobs = [
    {
        "title": "Frontend Developer",
        "company": "ZetaTech",
        "location": "Bangalore",
        "salary": "6-12 LPA",
        "level": "Fresher",
        "skills": ["html", "css", "javascript", "react"]
    },
    {
        "title": "Backend Developer",
        "company": "CodeHive",
        "location": "Pune",
        "salary": "7-14 LPA",
        "level": "Fresher",
        "skills": ["node", "express", "mongodb"]
    },
    {
        "title": "Full Stack Developer",
        "company": "DevCore",
        "location": "Hyderabad",
        "salary": "8-16 LPA",
        "level": "Fresher",
        "skills": ["html", "css", "javascript", "react", "node", "mongodb"]
    },
    {
        "title": "Software Engineer",
        "company": "Infosys",
        "location": "Chennai",
        "salary": "5-10 LPA",
        "level": "Entry",
        "skills": ["java", "oops", "sql", "data structures"]
    },
    {
        "title": "Data Analyst",
        "company": "TCS",
        "location": "Mumbai",
        "salary": "4-9 LPA",
        "level": "Entry",
        "skills": ["python", "sql", "excel", "pandas"]
    },
    {
        "title": "DevOps Engineer",
        "company": "Cloudify",
        "location": "Pune",
        "salary": "10-18 LPA",
        "level": "Intermediate",
        "skills": ["aws", "docker", "kubernetes", "ci/cd"]
    }
]

    # 🔥 Get latest resume
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        SELECT filename FROM resumes
        WHERE user_email=?
        ORDER BY id DESC LIMIT 1
    """, (session['user'],))
    file = cur.fetchone()
    conn.close()

    analyzed_jobs = []

    # ❗ Handle no resume case
    if not file:
        return render_template("partials/jobs.html", jobs=[], best_job=None)

    # 🔥 Extract text
    filepath = os.path.join(UPLOAD_FOLDER, file[0])
    text = extract_text(filepath).lower()

    # 🔥 Analyze each job
    for job in jobs:
        matched = []
        missing = []

        for skill in job["skills"]:
            if re.search(r'\b' + re.escape(skill) + r'\b', text):
                matched.append(skill)
            else:
                missing.append(skill)

        total = len(job["skills"])
        match_score = int((len(matched) / total) * 100) if total else 0

        # 🔥 AI SCORE
        ai_score = (match_score * 0.6) + (len(matched) * 5) - (len(missing) * 2)

        analyzed_jobs.append({
            "title": job["title"],
            "company": job["company"],
            "location": job["location"],
            "salary": job["salary"],     # (also add if using in UI)
            "level": job["level"],       # (same here)
            "match": match_score,
            "matched": matched,
            "missing": missing,
            "ai_score": ai_score
        })

    # 🔥 BEST JOB (AFTER LOOP)
    # Sort by best match
    analyzed_jobs = sorted(analyzed_jobs, key=lambda x: x["ai_score"], reverse=True)

# Best job
    best_job = analyzed_jobs[0] if analyzed_jobs else None
    return render_template(
        "partials/jobs.html",
        jobs=analyzed_jobs,
        best_job=best_job
    )
    
    
# profile card partial
    
@app.route('/update-profile', methods=['POST'])
def update_profile():
    if 'user' not in session:
        return {"status": "error", "msg": "Not logged in"}

    new_name = request.form.get('name', '').strip()

    if not new_name:
        return {"status": "error", "msg": "Name cannot be empty"}

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
        UPDATE users
        SET name=?
        WHERE email=?
    """, (new_name, session['user']))

    conn.commit()
    conn.close()

    # 🔥 ADD THIS LINE (CRITICAL FIX)
    session['name'] = new_name

    return {"status": "success"}

@app.route('/change-password', methods=['POST'])
def change_password():
    if 'user' not in session:
        return {"status": "error", "msg": "Not logged in"}

    old = request.form.get('old')
    new = request.form.get('new')

    if not old or not new:
        return {"status": "error", "msg": "All fields required"}

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("SELECT password FROM users WHERE email=?", (session['user'],))
    user = cur.fetchone()

    if not user:
        return {"status": "error", "msg": "User not found"}

    if user[0] != old:
        return {"status": "error", "msg": "Old password incorrect"}

    cur.execute("""
        UPDATE users
        SET password=?
        WHERE email=?
    """, (new, session['user']))

    conn.commit()
    conn.close()

    return {"status": "success"}

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/analyze', methods=['POST'])
def analyze():
    if 'user' not in session:
        return redirect('/login')

    file = request.files['resume']
    role = request.form['role'].strip().lower()


    filename = str(uuid.uuid4()) + "_" + file.filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)


    # 🔥 Extract text
    text = extract_text(filepath)
    print("TEXT LENGTH:", len(text))
    print("TEXT SAMPLE:", text[:200])

    if not text.strip():
        return "Unable to read file. Please upload a valid PDF or DOCX."
    role_skills = roles.get(role, [])

    # 🔥 Analyze
    score, matched = calculate_ats_score(text, role_skills)
    missing = [s for s in role_skills if s not in matched]
    
    status = "Strong" if score >= 75 else "Average" if score >= 50 else "Weak"

    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO resumes(user_email, filename, original_name, role, score, status)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (
    session['user'],
    filename,          # UUID filename (used for storage)
    file.filename,     # original clean name (used for UI)
    role,
    score,
    status
    ))

    conn.commit()
    conn.close()

    return render_template("result.html",
                           score=score,
                           matched=matched,
                           missing=missing,
                           role=role,
                           filename=file.filename,
                            filepath=filename)
    
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory('uploads', filename)

@app.route('/api/optimize', methods=['POST'])
def optimize_api():
    try:
        print("API HIT")

        data = request.get_json()
        filename = data.get("filename")
        role = data.get("role", "web developer")   # default role

        filepath = os.path.join(UPLOAD_FOLDER, filename)

        if not os.path.exists(filepath):
            return {"suggestions": ["File not found"]}

        text = extract_text(filepath)

        if not text:
            return {"suggestions": ["Could not read resume"]}

        # 🔥 GET ROLE SKILLS
        role_skills = roles.get(role, [])
        score, _ = calculate_ats_score(text, role_skills)

        # 🔥 CALCULATE MATCHED / MISSING
        import re

        matched = []
        for skill in role_skills:
            if re.search(r'\b' + re.escape(skill) + r'\b', text) or skill in text:
                matched.append(skill)
        missing = [s for s in role_skills if s not in matched]

        # 🔥 GENERATE SMART SUGGESTIONS
        suggestions = []

        if missing:
            suggestions.append(
                f"Add missing skills like {', '.join(missing[:3])} to match job requirements."
            )

        if matched:
            suggestions.append(
                f"Highlight your experience with {', '.join(matched[:3])} using real project examples."
            )

        if "experience" not in text:
            suggestions.append("Add a dedicated Experience section to improve ATS score.")

        if "projects" not in text:
            suggestions.append("Include a Projects section showcasing your work.")
        
        if score < 60:
            suggestions.append(f"Your ATS score is low ({score}%). Improve missing skills to increase chances.")

        if "projects" not in text:
            suggestions.append("Projects section missing. Adding projects can boost your profile.")

        if not any(char.isdigit() for char in text):
            suggestions.append("Add measurable achievements (e.g., improved performance by 30%).")

        if "developed" not in text and "built" not in text:
            suggestions.append("Use strong action verbs like Developed, Built, Implemented.")
            
        # Existing ones...

# 🔥 EXPERIENCE DEPTH
        if text.count("project") < 2:       
            suggestions.append("Add more project experiences to showcase practical skills.")

# 🔥 EDUCATION CHECK
        if "education" not in text:     
            suggestions.append("Include an Education section with degree and institution details.")

# 🔥 CONTACT INFO
        if "@" not in text:     
            suggestions.append("Add a professional email address for better recruiter reach.")

# 🔥 LENGTH CHECK
        word_count = len(text.split())
        if word_count < 300:
            suggestions.append("Resume is too short. Add more details about your work and projects.")
        elif word_count > 1200:
            suggestions.append("Resume is too long. Try to keep it concise and focused.")

# 🔥 SKILLS SECTION POSITION
        if "skills" not in text[:300]:
            suggestions.append("Move your Skills section to the top for better ATS visibility.")

# 🔥 KEYWORD DENSITY
        if len(matched) < len(role_skills) * 0.5:
            suggestions.append("Your resume lacks important keywords. Add more role-specific skills.")

# 🔥 ACTION VERBS VARIETY
        action_words = ["developed", "built", "designed", "implemented"]
        if not any(word in text for word in action_words):
            suggestions.append("Use diverse action verbs like Designed, Implemented, Optimized.")

# 🔥 ACHIEVEMENT QUALITY
        if "responsible for" in text:
            suggestions.append("Replace 'responsible for' with stronger action-based statements.")

# 🔥 PROJECT DETAILS
        if "github" not in text:
            suggestions.append("Add GitHub or portfolio links to showcase your work.")

# 🔥 CERTIFICATIONS
        if "certificate" not in text and "certification" not in text:
            suggestions.append("Add relevant certifications to strengthen your profile.")

# 🔥 FORMATTING
        if text.count("\n") < 10:
            suggestions.append("Improve formatting with clear sections and spacing.")

# 🔥 SUMMARY SECTION
        if "summary" not in text and "objective" not in text:
            suggestions.append("Add a short professional summary at the top.")

# 🔥 ROLE ALIGNMENT
        if role.lower() not in text:
            suggestions.append(f"Tailor your resume more towards the {role} role.")

# 🔥 TECH STACK CLARITY
        if "html" in text and "css" in text and "javascript" not in text:       
            suggestions.append("Add JavaScript to strengthen your web development profile.")

# 🔥 CONSISTENCY
        if text.lower().count("project") != text.count("Project"):      
            suggestions.append("Maintain consistent capitalization across your resume.")

# 🔥 NUMBERS USAGE
        numbers = sum(c.isdigit() for c in text)
        if numbers < 5:
            suggestions.append("Use more numbers to highlight impact and achievements.")

# 🔥 TEAMWORK / SOFT SKILLS
        if "team" not in text:
            suggestions.append("Mention teamwork or collaboration experience.")

        suggestions = suggestions[:8]

        return {"suggestions": suggestions}

    except Exception as e:
        print("🔥 ERROR:", e)

        return {
            "suggestions": [
                "Add more relevant skills based on the role",
                "Use action verbs like Developed, Built",
                "Include measurable achievements",
                "Improve formatting consistency",
                "Tailor resume for job description"
            ]
        }

if __name__ == "__main__":
    app.run(debug=True)