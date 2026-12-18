import csv
from sqlalchemy import create_engine, inspect, text
#from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import declarative_base, joinedload
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship

import datetime
from sqlalchemy.orm import sessionmaker
import os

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
     
@app.route("/admin")
def index():
    return render_template("index.html")   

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

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8001, debug=True)