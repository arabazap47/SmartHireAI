import re

def analyze_resume(text, role_skills):
    matched = []
    missing = []

    for skill in role_skills:
        if skill in text:
            matched.append(skill)
        else:
            missing.append(skill)

    score = int((len(matched) / len(role_skills)) * 100)

    return score, matched, missing

def calculate_ats_score(text, role_skills):
    text = text.lower()

    # Clean text → words only
    words = re.findall(r'\b\w+\b', text)

    # 1. Skill Match (exact match)
    matched = []
    for skill in role_skills:
        if re.search(r'\b' + re.escape(skill) + r'\b', text):
            matched.append(skill)

    skill_score = len(matched) / len(role_skills) if role_skills else 0

    # 2. Keyword Density (accurate)
    keyword_count = 0
    for skill in role_skills:
        keyword_count += len(re.findall(r'\b' + re.escape(skill) + r'\b', text))

    density = keyword_count / len(words) if words else 0
    density_score = min(density * 15, 1)  # slightly stronger weight

    # 3. Resume Length
    length = len(words)
    if 400 <= length <= 1200:
        length_score = 1
    elif 250 <= length < 400:
        length_score = 0.7
    else:
        length_score = 0.4

    # 4. Section Detection (improved)
    sections = {
    "experience": ["experience", "work experience"],
    "education": ["education", "academic"],
    "skills": ["skills", "technical skills"],
    "projects": ["projects", "project"],
    "summary": ["summary", "profile", "objective"]
}

    found_sections = 0

    for key, variations in sections.items():
        if any(v in text for v in variations):
            found_sections += 1

    score = found_sections / len(sections)

# 🔥 penalties (this makes variation happen)
    if "skills" not in text:
        score -= 0.2
    if "experience" not in text:
        score -= 0.2
    if len(words) < 300:
        score -= 0.1

    section_score = max(score, 0)

    # FINAL SCORE
    final_score = (
        skill_score * 0.4 +
        density_score * 0.2 +
        length_score * 0.2 +
        section_score * 0.2
    ) * 100

    return int(final_score), matched, int(section_score * 100)