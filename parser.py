import PyPDF2
import docx
import os

def extract_text(filepath):
    text = ""

    try:
        ext = os.path.splitext(filepath)[1].lower()

        # ✅ PDF
        if ext == ".pdf":
            with open(filepath, "rb") as file:
                reader = PyPDF2.PdfReader(file)

                for page in reader.pages:
                    text += page.extract_text() or ""

        # ✅ DOCX
        elif ext == ".docx":
            doc = docx.Document(filepath)

    # 🔥 Extract paragraphs
            for para in doc.paragraphs:
                text += para.text + "\n"

    # 🔥 Extract tables (VERY IMPORTANT)
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        text += cell.text + " "

        else:
            print("Unsupported file type")

    except Exception as e:
        print("Error reading file:", e)
        return ""

    return text.strip().lower()