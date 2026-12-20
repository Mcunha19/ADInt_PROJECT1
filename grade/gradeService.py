import os
import requests
from log_client import logged_request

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

def listExamGradesOrderedByExamId():
    return session.query(ExamGrade).order_by(ExamGrade.exam_id.asc()).all()

def getExamGradeBySheet(sheet_id):
    return session.query(ExamGrade).filter_by(
        sheet_id=sheet_id
    ).first()


Base.metadata.create_all(engine) #Create tables for the data models

Session = sessionmaker(bind=engine)
session = Session()

from flask import Flask, Response, render_template, request, abort, flash, redirect, send_file, url_for, jsonify
from werkzeug.utils import secure_filename
import pymupdf
from pathlib import Path
from uuid import uuid4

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
EXAM_PRESENCE_SERVICE_URL = "http://127.0.0.1:8004"
CORRECTION_SERVICE_URL = "http://127.0.0.1:8003"

def get_safe_file_path(path_value):
    path = Path(path_value).resolve()
    if not path.is_relative_to(FILES_DIRECTORY.resolve()) or not path.is_file():
        abort(404)
    return path


@app.route("/grade")
def index():
    student_id = request.headers.get("X-User-ID", type=int)
    if student_id is None:
        abort(401)
    response = logged_request(
        method="GET",
        url="{}/admin/api/enrolledStudent/{}".format(ADMIN_SERVICE_URL, student_id),
        client="Grade",
        server="Admin",
        user_id=student_id,
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="EnrolledStudent",
        timeout=5,
    )
    if response.status_code != 200:
        return jsonify({"error": "Could not load enrollments from Admin Service."}), 503

    enrolled_exams = {exam["exam_id"]: exam for exam in response.json()}

    presence_response = logged_request(
        method="GET",
        url="{}/examPresence/api/student/{}".format(EXAM_PRESENCE_SERVICE_URL, student_id),
        client="Grade",
        server="ExamPresence",
        user_id=student_id,
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="ExamPresence",
        timeout=5,
    )
    if presence_response.status_code != 200:
        return jsonify({"error": "Could not load exam presence from Exam Presence Service."}), 503

    attendances = {
        attendance["exam_id"]: attendance["resolution_sheet_id"]
        for attendance in presence_response.json()
    }

    exams = []
    for exam_id, exam in enrolled_exams.items():
        sheet_id = attendances.get(exam_id)
        grade = getExamGradeBySheet(sheet_id) if sheet_id is not None else None
        if grade is not None and grade.exam_id != exam_id:
            grade = None

        exams.append({
            "course": exam["course_name"],
            "date": exam["date"],
            "grade": grade.grade if grade is not None else None,
            "sheet_id": sheet_id,
        })

    return render_template("index.html", exams=exams, student_id=student_id)

@app.route("/grade/pdf/<int:sheet_id>/original")
def original_exam_pdf(sheet_id):
    try:
        correction_response = logged_request(
            method="GET",
            url="{}/correction/pdf/{}/original".format(CORRECTION_SERVICE_URL, sheet_id),
            client="Grade",
            server="Correction",
            headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
            resource="ResolutionSheet",
            timeout=5,
        )
    except requests.RequestException:
        return jsonify({"error": "Could not load resolution sheet from Correction Service."}), 503

    return Response(
        correction_response.content,
        status=correction_response.status_code,
        content_type=correction_response.headers.get("Content-Type", "application/pdf"),
    )

@app.route("/grade/api/calculateGrade", methods=['POST'])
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
