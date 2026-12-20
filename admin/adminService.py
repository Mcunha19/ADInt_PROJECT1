import csv
from sqlalchemy import create_engine, inspect, text
#from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import declarative_base, joinedload
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship

import datetime
from sqlalchemy.orm import sessionmaker
import os
from urllib.parse import urlsplit
import requests
from log_client import logged_request

#SLQ access layer initialization
DATABASE_FILE = "adminDB.sqlite"
db_exists = False
if os.path.exists(DATABASE_FILE):
    db_exists = True
    print("\t database already exists")

engine = create_engine('sqlite:///%s'%(DATABASE_FILE), echo=False) #echo = True shows all SQL calls

Base = declarative_base()

class Course(Base):
    __tablename__ = "course"
    name = Column(String, primary_key=True)
    exams = relationship("Exam", back_populates="course")


class ProfessorCourse(Base):
    __tablename__ = "professor_course"
    professor_id = Column(Integer, primary_key=True)
    course_name = Column(String, ForeignKey("course.name"), primary_key=True)


class Exam(Base):
    __tablename__ = 'exam'
    id = Column(Integer, primary_key=True)
    course_name = Column(String, ForeignKey("course.name"), nullable=False)
    date = Column(DateTime)
    course = relationship("Course", back_populates="exams")

    def __repr__(self):
        return "<Exam(id='%d', course='%s', date='%s')>" % (
            self.id, self.course_name, self.date)


def newExam(course_name, date):
    course_name = course_name.strip()
    course = session.get(Course, course_name)
    exam = Exam(course=course, date=date)
    session.add(exam)
    session.commit()

def getExams():
    return session.query(Exam).all()

def getExamsByCourse(course_name):
    return session.query(Exam).filter(Exam.course_name == course_name).all()

def getExamsByDate(date):
    return session.query(Exam).filter(Exam.date == date).all()

class EnrolledStudent(Base):
    __tablename__ = 'enrolled_student'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    exam_id = Column(Integer, ForeignKey('exam.id'))
    exam = relationship("Exam", backref="enrolled_students")
    def __repr__(self):
        return "<EnrolledStudent(id='%d', user_id='%d', exam_id='%d')>" % (
                                self.id, self.user_id, self.exam_id)

def newEnrolledStudent(user_id, exam_id):
    enrolled_student = EnrolledStudent(user_id = user_id, exam_id = exam_id)
    session.add(enrolled_student)
    session.commit()

def getEnrolledStudents():
    return session.query(EnrolledStudent).all()

def getEnrolledStudentsByUserId(user_id):
    return session.query(EnrolledStudent).filter(EnrolledStudent.user_id == user_id).all()

def getEnrolledStudentsByExamId(exam_id):
    return session.query(EnrolledStudent).filter(EnrolledStudent.exam_id == exam_id).all()

def countEnrolledStudentsByExamId(exam_id):
    return session.query(EnrolledStudent).filter(EnrolledStudent.exam_id == exam_id).count()


Base.metadata.create_all(engine) #Create tables for the data models

Session = sessionmaker(bind=engine)
session = Session()

from xmlrpc import client as xmlrpc_client
from flask import Flask, jsonify, redirect, render_template, request, url_for
app = Flask(__name__)

printing_service = xmlrpc_client.ServerProxy("http://localhost:8002/RPC")
EXAM_PRESENCE_SERVICE_URL = "http://127.0.0.1:8004"
CORRECTION_SERVICE_URL = "http://127.0.0.1:8003"
USER_SERVICE_URL = "http://127.0.0.1:8000"


def get_service_data(url):
    try:
        response = logged_request(
            method="GET",
            url=url,
            client="Admin",
            server=urlsplit(url).netloc,
            user_id=request.headers.get("X-User-ID", type=int),
            headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
            resource="Dashboard",
            timeout=5,
        )
        if response.status_code == 200:
            return response.json()
    except (requests.RequestException, ValueError):
        pass
    return None


def group_by_exam(rows, key):
    grouped = {}
    for row in rows or []:
        grouped.setdefault(row[key], []).append(row)
    return grouped


def build_dashboard(exams, attendances, scans):
    enrollments = {}
    for enrollment in getEnrolledStudents():
        enrollments.setdefault(enrollment.exam_id, set()).add(enrollment.user_id)

    attendance_by_exam = group_by_exam(attendances, "exam_id")
    scan_by_exam = group_by_exam(scans, "exam_id")
    dashboard = []

    for exam in exams:
        enrolled = enrollments.get(exam.id, set())
        exam_attendances = attendance_by_exam.get(exam.id, [])
        attended = {row["student_id"] for row in exam_attendances}
        exam_scans = [scan for scan in scan_by_exam.get(exam.id, []) if scan["uploaded"]]
        uploaded = {scan["sheet_id"] for scan in exam_scans}
        expected = {
            row["resolution_sheet_id"]
            for row in exam_attendances
            if row["resolution_sheet_id"] is not None
        }

        dashboard.append({
            "exam": exam,
            "enrolled": len(enrolled),
            "attended": len(enrolled & attended) if attendances is not None else None,
            "absent": len(enrolled - attended) if attendances is not None else None,
            "missing_sheets": len(expected - uploaded)
            if attendances is not None and scans is not None else None,
            "Scans": len(exam_scans)
            if scans is not None else None,
            "pending_corrections": sum(len(scan["pending_questions"]) for scan in exam_scans)
            if scans is not None else None,
            "corrected_sheets": sum(scan["corrected"] for scan in exam_scans)
            if scans is not None else None,
        })

    return dashboard


@app.route("/admin")
def index():
    attendances = get_service_data(EXAM_PRESENCE_SERVICE_URL + "/examPresence/api/attendances")
    scans = get_service_data(CORRECTION_SERVICE_URL + "/correction/api/scan_data")

    return render_template(
        "index.html",
        dashboard=build_dashboard(getExams(), attendances, scans),
        attendance_available=attendances is not None,
        scans_available=scans is not None,
    )

@app.route("/admin/manageCourses", methods=['GET', 'POST'])
def manage_courses():
    if request.method == 'POST':
        course_name = request.form.get('course_name', '').strip()
        if course_name:
            if session.get(Course, course_name) is None:
                session.add(Course(name=course_name))
                session.commit()
        else:
            professor_id = int(request.form['professor_id'])
            course_name = request.form['courses']

            session.query(ProfessorCourse).filter_by(professor_id=professor_id).delete()
            session.add(ProfessorCourse(
                professor_id=professor_id,
                course_name=course_name,
            ))
            session.commit()

    professors_response = logged_request(
        method="GET",
        url="{}/user/api/users/professor".format(USER_SERVICE_URL),
        client="Admin",
        server="User",
        user_id=request.headers.get("X-User-ID", type=int),
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="Professor",
        timeout=5,
    )

    return render_template(
        "manageCourses.html",
        courses=session.query(Course).order_by(Course.name).all(),
        professors=professors_response.json() if professors_response.status_code == 200 else [],
    )


@app.route("/admin/listExams", methods=['GET'])
def listExams():
    exams = getExams()
    return render_template("listExams.html", exams=exams)

@app.route("/admin/addExam", methods=['GET', 'POST'])
def addExam():
    if request.method == 'POST':
        course_name = request.form["course"].strip()
        date = datetime.datetime.fromisoformat(request.form["date"])
        newExam(course_name, date)
    return render_template("addExam.html")

@app.route("/admin/listEnrolledStudents", methods=['GET'])
def listEnrolledStudents():
    enrolled_students = getEnrolledStudents()
    return render_template("listEnrolledStudents.html", enrolled_students=enrolled_students)

@app.route("/admin/addBulkEnrolledStudents", methods=['GET', 'POST'])
def addBulkEnrolledStudents():
    if request.method == 'POST':
        uploaded_file = request.files["csv_file"]
        reader = csv.DictReader(uploaded_file.read().decode("utf-8-sig").splitlines())
        for row in reader:
            session.add(
                EnrolledStudent(
                    user_id=int(row["user_id"]),
                    exam_id=int(row["exam_id"]),
                )
            )
        session.commit()
    return render_template("addBulkEnrolledStudents.html")

@app.route("/admin/orderPrintingSheets", methods=['GET', 'POST'])
def orderPrintingSheets():
    if request.method == 'POST':
        exam_id = request.form['examId']
        exam_course = request.form['examCourse']
        #exam_question_count = 4
        enrolled_student_count = countEnrolledStudentsByExamId(exam_id)
        printSuccess = printing_service.print_resolution_sheets(exam_id, exam_course, enrolled_student_count)
        print(f"Printing resolution sheets for exam {exam_id} with {enrolled_student_count} students: {'Success' if printSuccess else 'Failure'}")
        return render_template("orderPrintingSheets.html", exams=getExams(), printSuccess=printSuccess, exam_id=exam_id)
    return render_template("orderPrintingSheets.html", exams=getExams())

@app.route("/admin/api/validateProfessorCourse/<int:professor_id>/<int:exam_id>", methods=["GET"])
def validate_professor_course(professor_id, exam_id):
    exam = session.get(Exam, exam_id)
    if exam is None:
        return jsonify({"error": "Exam not found"}), 404

    assignment = session.query(ProfessorCourse).filter_by(
        professor_id=professor_id,
        course_name=exam.course_name,
    ).first()
    if assignment is None:
        return jsonify({"error": "Professor is not assigned to this course"}), 409

    return jsonify({
        "professor_id": professor_id,
        "exam_id": exam_id,
        "course_name": exam.course_name,
    }), 200


@app.route("/admin/api/exam/<int:exam_id>", methods=["GET"])
def get_exam_by_id(exam_id):
    exam = session.query(Exam).filter(Exam.id == exam_id).first()
    if exam is None:
        return jsonify({"error": "Exam not found"}), 404
    return jsonify({
        "id": exam.id,
        "course_name": exam.course_name,
        "date": exam.date,
    }), 200

@app.route("/admin/api/exams", methods=["GET"])
def get_exams():
    exams = session.query(Exam).all()
    return jsonify([{
        "id": exam.id,
        "course_name": exam.course_name,
        "date": exam.date,
    } for exam in exams]), 200

@app.route("/admin/api/enrolledStudent/<int:user_id>/<int:exam_id>", methods=["GET"])
def get_enrolled_student(user_id, exam_id):
    enrolled_student = session.query(EnrolledStudent).filter(EnrolledStudent.user_id == user_id, EnrolledStudent.exam_id == exam_id).first()
    if enrolled_student is None:
        return jsonify({"error": "Enrolled student not found"}), 404
    return jsonify({
        "id": enrolled_student.id,
        "user_id": enrolled_student.user_id,
        "exam_id": enrolled_student.exam_id,
    }), 200

@app.route("/admin/api/enrolledStudent/<int:user_id>", methods=["GET"])
def get_enrolled_students_by_user(user_id):
    enrolled_students = session.query(EnrolledStudent).filter(EnrolledStudent.user_id == user_id).all()
    return jsonify([{
        "id": enrollment.id,
        "user_id": enrollment.user_id,
        "exam_id": enrollment.exam_id,
        "course_name": enrollment.exam.course_name,
        "date": enrollment.exam.date,
    } for enrollment in enrolled_students]), 200

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8001, debug=True)