import os
import requests

from sqlalchemy import create_engine
#from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, String, Boolean, Float
from sqlalchemy import ForeignKey
from sqlalchemy.orm import relationship

from sqlalchemy.orm import sessionmaker

#SLQ access layer initialization
DATABASE_FILE = "gradeDB.sqlite"
db_exists = False
if os.path.exists(DATABASE_FILE):
    db_exists = True
    print("\t database already exists")

engine = create_engine('sqlite:///%s'%(DATABASE_FILE), echo=False) #echo = True shows all SQL calls

Base = declarative_base()

#Declaration of data
class ExamGrade(Base):
    __tablename__ = 'exam_grade'
    id = Column(Integer, primary_key=True)
    exam_id = Column(Integer)
    sheet_id = Column(Integer)
    grade = Column(Float)
    def __repr__(self):
        return "<ExamGrade(id=%d, exam_id='%d', sheet_id='%d', grade='%f')>" % (
                                self.id, self.exam_id, self.sheet_id, self.grade)

def newExamGrade(exam_id, sheet_id, grade):
    grade = ExamGrade(exam_id=exam_id, sheet_id=sheet_id, grade=grade)
    session.add(grade)
    session.commit()

def listExamGrades():
    return session.query(ExamGrade).all()

def getExamGradeBySheet(sheet_id):
    return session.query(ExamGrade).filter_by(
        sheet_id=sheet_id
    ).first()


Base.metadata.create_all(engine) #Create tables for the data models

Session = sessionmaker(bind=engine)
session = Session()

from flask import Flask, render_template, request, abort, flash, redirect, send_file, url_for, jsonify
from werkzeug.utils import secure_filename
import pymupdf
from pathlib import Path
from uuid import uuid4
import process_student_answers

app = Flask(__name__)
     
app.secret_key = "correction-service-development-key"
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

SERVICE_DIRECTORY = Path(__file__).resolve().parent
FILES_DIRECTORY = SERVICE_DIRECTORY / "files"
FILES_DIRECTORY.mkdir(parents=True, exist_ok=True)

MAX_GRADE = 20.0
MAX_QUESTION_GRADE = 100.0
GRADE_MULTIPLIER = MAX_GRADE / MAX_QUESTION_GRADE

ADMIN_SERVICE_URL = "http://127.0.0.1:8001"

def get_safe_file_path(path_value):
    path = Path(path_value).resolve()
    if not path.is_relative_to(FILES_DIRECTORY.resolve()) or not path.is_file():
        abort(404)
    return path


@app.route("/gradeService")
def index():
    grades = listExamGrades()
    if not grades:
        return render_template("index.html", exams=[])

    response = requests.get(
        "{}/admin/api/exams".format(ADMIN_SERVICE_URL),
        timeout=5,
    )
    if response.status_code != 200:
        return jsonify({"error": "Could not load exams from Admin Service."}), 503

    exams_by_id = {exam["id"]: exam for exam in response.json()}
    exams = []
    for grade in grades:
        exam = exams_by_id.get(grade.exam_id)
        if exam is None:
            return jsonify({"error": "Exam {} was not found in Admin Service.".format(grade.exam_id)}), 502
        exams.append({
            "course": exam["course_name"],
            "date": exam["date"],
            "grade": grade.grade,
            "sheet_id": grade.sheet_id,
        })

    return render_template("index.html", exams=exams)

@app.route("/gradeService/api/calculateGrade", methods=['POST'])
def calculate_grade():
    data = request.get_json()
    questions = data["corrected_questions"]
    if not questions:
        return jsonify({"error": "No corrected questions were provided."}), 400

    grade = sum(question["grade"] for question in questions)
    grade = grade * GRADE_MULTIPLIER / len(questions)
    newExamGrade(data["exam_id"], data["sheet_id"], grade)
    return jsonify(True), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8005, debug=True)
