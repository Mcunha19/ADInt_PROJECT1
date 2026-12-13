import pymupdf
from sqlalchemy import create_engine
#from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float
from sqlalchemy import ForeignKey
from sqlalchemy.orm import relationship

import datetime
from sqlalchemy.orm import sessionmaker
import os
from pathlib import Path
import requests

#SLQ access layer initialization
DATABASE_FILE = "printingDB.sqlite"
db_exists = False
if os.path.exists(DATABASE_FILE):
    db_exists = True
    print("\t database already exists")

engine = create_engine('sqlite:///%s'%(DATABASE_FILE), echo=False) #echo = True shows all SQL calls

Base = declarative_base()

#Declaration of data
class StudentExamAttendance(Base):
    __tablename__ = 'resolution_sheet'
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

from flask import Flask, jsonify, render_template, request, send_from_directory, flash, abort
app = Flask(__name__)

USER_SERVICE_URL = "http://127.0.0.1:8000"
ADMIN_SERVICE_URL = "http://127.0.0.1:8001"

@app.route("/")
def index():
    exams = requests.get(
        "{}/api/exams".format(ADMIN_SERVICE_URL),
        timeout=5,
    )
    return render_template("index.html", exams=exams.json())

@app.route("/registerAttendance", methods=['POST'])   
def register_attendance():
    student_id = request.form['student_id']
    exam_id = request.form['exam_id']
    resolution_sheet_id = request.form['resolution_sheet_id']
    date = request.form['date']

    response = requests.get(
        "{}/api/user/{}".format(USER_SERVICE_URL, student_id),
        timeout=5,
    )

    if response.status_code != 200:
        abort(503, description="Could not load user profile.")

    response = requests.get(
        "{}/api/exam/{}".format(ADMIN_SERVICE_URL, exam_id),
        timeout=5,
    )
    
    if response.status_code != 200:
        abort(503, description="Could not load the specified exam.")

    response = requests.get(
        "{}/api/enrolledStudent/{}/{}".format(USER_SERVICE_URL, student_id, exam_id),
        timeout=5,
    )
    
    if response.status_code != 200:
        abort(503, description="Student is not enrolled in the specified exam.")

    newStudentExamAttendance(student_id=student_id, exam_id=exam_id, resolution_sheet_id=resolution_sheet_id, date=date)


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8004, debug=True)
