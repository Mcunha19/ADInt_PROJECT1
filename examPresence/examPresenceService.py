from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, DateTime, UniqueConstraint
from sqlalchemy.exc import IntegrityError

import datetime
from sqlalchemy.orm import sessionmaker
import os
import requests
from log_client import logged_request

#SLQ access layer initialization
DATABASE_FILE = "examPresenceDB.sqlite"
db_exists = False
if os.path.exists(DATABASE_FILE):
    db_exists = True
    print("\t database already exists")

engine = create_engine('sqlite:///%s'%(DATABASE_FILE), echo=False) #echo = True shows all SQL calls

Base = declarative_base()

#Declaration of data
class StudentExamAttendance(Base):
    __tablename__ = 'resolution_sheet'
    __table_args__ = (
        UniqueConstraint("student_id", "exam_id", name="uq_student_exam_attendance"),)
    id = Column(Integer, primary_key=True)
    student_id = Column(Integer)
    exam_id = Column(Integer)
    resolution_sheet_id = Column(Integer)
    date = Column(DateTime)
    def __repr__(self):
        return "<StudentExamAttendance(id='%d', student_id='%d', exam_id='%d', resolution_sheet_id='%d', date='%s')>" % (
                                self.id, self.student_id, self.exam_id, self.resolution_sheet_id, self.date)

def newStudentExamAttendance(student_id, exam_id, resolution_sheet_id, date):
    student_exam_attendance = StudentExamAttendance(student_id = student_id, exam_id = exam_id, resolution_sheet_id = resolution_sheet_id, date = date)
    session.add(student_exam_attendance)
    session.commit()

def getAllStudentExamAttendances():
    return session.query(StudentExamAttendance).all()


Base.metadata.create_all(engine) #Create tables for the data models

Session = sessionmaker(bind=engine)
session = Session()

from flask import Flask, jsonify, render_template, request, send_from_directory, flash
app = Flask(__name__)

USER_SERVICE_URL = "http://127.0.0.1:8000"
ADMIN_SERVICE_URL = "http://127.0.0.1:8001"
PRINTING_SERVICE_URL = "http://127.0.0.1:8002"

@app.route("/examPresence")
def index():
    exams = logged_request(
        method="GET",
        url="{}/admin/api/exams".format(ADMIN_SERVICE_URL),
        client="ExamPresence",
        server="Admin",
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="Exam",
        timeout=5,
    )
    return render_template("index.html", exams=exams.json())

@app.route("/examPresence/registerAttendance", methods=['POST'])   
def register_attendance():
    student_id = request.form['student_id']
    exam_id = request.form['exam_id']
    resolution_sheet_id = request.form['resolution_sheet_id']
    date = datetime.datetime.fromisoformat(request.form['date'])

    response = logged_request(
        method="GET",
        url="{}/user/api/user/{}".format(USER_SERVICE_URL, student_id),
        client="ExamPresence",
        server="User",
        user_id=int(student_id),
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="User",
        timeout=5,
    )

    if response.status_code != 200:
        return jsonify({"error": "Could not load user profile."}), 503

    response = logged_request(
        method="GET",
        url="{}/admin/api/exam/{}".format(ADMIN_SERVICE_URL, exam_id),
        client="ExamPresence",
        server="Admin",
        user_id=int(student_id),
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="Exam",
        timeout=5,
    )
    
    if response.status_code != 200:
        return jsonify({"error": "Could not load the specified exam."}), 503

    response = logged_request(
        method="GET",
        url="{}/admin/api/enrolledStudent/{}/{}".format(ADMIN_SERVICE_URL, student_id, exam_id),
        client="ExamPresence",
        server="Admin",
        user_id=int(student_id),
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="EnrolledStudent",
        timeout=5,
    )
    
    if response.status_code != 200:
        return jsonify({"error": "Student is not enrolled in the specified exam."}), 503

    response = logged_request(
        method="GET",
        url="{}/printing/api/resolutionSheet/{}".format(PRINTING_SERVICE_URL, resolution_sheet_id),
        client="ExamPresence",
        server="Printing",
        user_id=int(student_id),
        headers={"X-Tracking-ID": request.headers.get("X-Tracking-ID")},
        resource="ResolutionSheet",
        timeout=5,
    )
    if response.status_code != 200:
        return jsonify({"error": "Could not validate resolution sheet."}), 503

    try:
        newStudentExamAttendance(student_id=student_id, exam_id=exam_id, resolution_sheet_id=resolution_sheet_id, date=date)
        return jsonify({"message": "Attendance registered successfully."}), 201
    except IntegrityError:
        session.rollback()
        return jsonify({"error": "Attendance already registered for this student and exam."}), 409

@app.route("/examPresence/api/student/<int:student_id>", methods=["GET"])
def get_attendances_by_student(student_id):
    attendances = session.query(StudentExamAttendance).filter(
        StudentExamAttendance.student_id == student_id
    ).all()
    return jsonify([{
        "id": attendance.id,
        "student_id": attendance.student_id,
        "exam_id": attendance.exam_id,
        "resolution_sheet_id": attendance.resolution_sheet_id,
        "date": attendance.date,
    } for attendance in attendances]), 200


@app.route("/examPresence/api/attendances", methods=["GET"])
def get_all_attendances():
    attendances = getAllStudentExamAttendances()
    return jsonify([{
        "student_id": attendance.student_id,
        "exam_id": attendance.exam_id,
        "resolution_sheet_id": attendance.resolution_sheet_id,
    } for attendance in attendances]), 200


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8004, debug=True)
