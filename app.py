from flask import Flask, render_template, request, redirect, session, send_from_directory
from parser import extract_text
from roles import roles
from scorer import analyze_resume
from scorer import calculate_ats_score
import os
import sqlite3
import uuid
import re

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
    SELECT filename, original_name, role, score, status
    FROM resumes
    WHERE id=? AND user_email=?
    """, (id, session['user']))

    data = cur.fetchone()
    conn.close()

    if not data:
        return "Not Found"

    return render_template("result.html",
    filepath=data[0],   # UUID filename
    filename=data[1],   # original name
    role=data[2],
    score=data[3],
    status=data[4]
)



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

    # 🔥 Generate unique filename
    filename = str(uuid.uuid4()) + "_" + file.filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # 🔥 Extract text
    text = extract_text(filepath)

    if not text.strip():
        return "Unable to read file. Please upload a valid PDF or DOCX."

    role_skills = roles.get(role, [])

    # 🔥 UPDATED: get more metrics
    score, matched, structure_score = calculate_ats_score(text, role_skills)

    # 🔥 Missing skills
    missing = []
    for skill in role_skills:
        if not re.search(r'\b' + re.escape(skill) + r'\b', text):
            missing.append(skill)

    # 🔥 Skill match %
    total = len(role_skills)
    skill_match = int((len(matched) / total) * 100) if total else 0

    # 🔥 Keyword score (simple version)

# recalc density separately OR modify function to return it
    words = re.findall(r'\b\w+\b', text)

    keyword_count = sum(len(re.findall(r'\b' + re.escape(skill) + r'\b', text)) for skill in role_skills)
    density = keyword_count / len(words) if words else 0
    keyword_score = int(min(density * 20, 1) * 100)

    # 🔥 Status
    status = "Strong" if score >= 75 else "Average" if score >= 50 else "Weak"

    # 🔥 Save to DB
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO resumes(user_email, filename, original_name, role, score, status)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (
        session['user'],
        filename,          # ✅ UUID filename (important for preview)
        file.filename,     # ✅ original name (UI only)
        role,
        score,
        status
    ))

    conn.commit()
    conn.close()

    # 🔥 IMPORTANT: pass BOTH filenames + metrics
    return render_template("result.html",
        score=score,
        matched=matched,
        missing=missing,
        role=role,

        filename=file.filename,   # display name
        filepath=filename,        # actual file for iframe

        skill_match=skill_match,
        keyword_score=keyword_score,
        structure_score=structure_score
    )
    
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory('uploads', filename)

@app.route('/api/optimize', methods=['POST'])
def optimize_api():
    try:
        data = request.get_json()

        filename = data.get("filename")
        role = data.get("role")

        if not filename:
            return {"suggestions": ["Filename missing"]}

        # 🔥 DEFAULT ROLE FIX
        if not role or role.strip() == "":
            role = "web developer"

        role = role.strip().lower()

        filepath = os.path.join(UPLOAD_FOLDER, filename)

        print("FILEPATH:", filepath)
        print("ROLE:", role)

        if not os.path.exists(filepath):
            return {"suggestions": ["File not found"]}

        text = extract_text(filepath).lower()

        if not text:
            return {"suggestions": ["Could not read resume"]}

        role_skills = roles.get(role, [])

        # 🔥 SAFE MATCHING
        matched = []
        for skill in role_skills:
            if re.search(r'\b' + re.escape(skill) + r'\b', text):
                matched.append(skill)

        missing = [s for s in role_skills if s not in matched]

        suggestions = []

        # 🔥 1. ROLE-SPECIFIC SKILL GAP
        if missing:
            suggestions.append({
                "msg": f"For a {role}, you're missing key skills like {', '.join(missing[:3])}. Add them with real project usage.",
                "priority": 10
            })

        # 🔥 2. COVERAGE
        coverage = len(matched) / len(role_skills) if role_skills else 0
        if coverage < 0.5:
            suggestions.append({
                "msg": f"Your profile is weak for a {role}. Improve missing skills to increase job match.",
                "priority": 9
            })

        # 🔥 3. EXPERIENCE
        if "experience" not in text:
            suggestions.append({
                "msg": "Add an Experience section. It is critical for ATS ranking.",
                "priority": 10
            })
        elif not any(word in text for word in ["developed", "built", "implemented", "designed"]):
            suggestions.append({
                "msg": "Use strong action verbs like Developed, Built, Implemented in experience.",
                "priority": 8
            })

        # 🔥 4. PROJECTS
        project_count = text.count("project")

        if project_count == 0:
            suggestions.append({
                "msg": f"No projects found. For a {role}, projects are essential.",
                "priority": 10
            })
        elif project_count < 2:
            suggestions.append({
                "msg": "Add at least 2–3 strong projects.",
                "priority": 8
            })

        # 🔥 5. ROLE-SPECIFIC LOGIC (FIXED)
        if role == "data analyst":
            if not any(k in text for k in ["sql", "excel", "pandas"]):
                suggestions.append({
                    "msg": "Add real data analysis projects using SQL, Excel, Pandas.",
                    "priority": 9
                })

        elif role == "web developer":
            if not any(k in text for k in ["website", "frontend", "backend"]):
                suggestions.append({
                    "msg": "Showcase deployed websites or full-stack apps.",
                    "priority": 9
                })

        elif role == "software engineer":
            if not any(k in text for k in ["dsa", "algorithm"]):
                suggestions.append({
                    "msg": "Mention Data Structures & Algorithms practice.",
                    "priority": 9
                })

        # 🔥 6. NUMBERS IMPACT
        if sum(c.isdigit() for c in text) < 5:
            suggestions.append({
                "msg": "Add measurable achievements (e.g., improved performance by 30%).",
                "priority": 8
            })

        # 🔥 7. LENGTH
        word_count = len(text.split())

        if word_count < 300:
            suggestions.append({
                "msg": "Resume is too short. Add more detailed content.",
                "priority": 7
            })
        elif word_count > 1200:
            suggestions.append({
                "msg": "Resume is too long. Keep it concise.",
                "priority": 6
            })

        # 🔥 SORT
        suggestions = sorted(suggestions, key=lambda x: x["priority"], reverse=True)
        suggestions = [s["msg"] for s in suggestions[:6]]

        return {"suggestions": suggestions}

    except Exception as e:
        print("ERROR:", e)
        return {"suggestions": ["Error generating suggestions"]}


if __name__ == "__main__":
    app.run(debug=True)