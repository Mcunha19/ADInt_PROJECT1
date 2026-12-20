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

#SLQ access layer initialization
DATABASE_FILE = "printingDB.sqlite"
db_exists = False
if os.path.exists(DATABASE_FILE):
    db_exists = True
    print("\t database already exists")

engine = create_engine('sqlite:///%s'%(DATABASE_FILE), echo=False) #echo = True shows all SQL calls

Base = declarative_base()

#Declaration of data
class ResolutionSheet(Base):
    __tablename__ = 'resolution_sheet'
    id = Column(Integer, primary_key=True)
    exam_id = Column(Integer)
    sheet_pdf_file_name = Column(String)
    def __repr__(self):
        return "<ResolutionSheet(id=%d exam_id=%d, sheet_pdf_file_name='%s')>" % (
                                self.id, self.exam_id, self.sheet_pdf_file_name)

def newResolutionSheet(exam_id, sheet_pdf_file_name):
    resolution_sheet = ResolutionSheet(exam_id = exam_id, sheet_pdf_file_name = sheet_pdf_file_name)
    session.add(resolution_sheet)
    session.commit()

def getAllResolutionSheets():
    return session.query(ResolutionSheet).all()


Base.metadata.create_all(engine) #Create tables for the data models

Session = sessionmaker(bind=engine)
session = Session()

from flask import Flask, jsonify, render_template, request, send_from_directory, flash
from flaskext.xmlrpc import XMLRPCHandler
import generate_resolution_sheets
from uuid import uuid4
app = Flask(__name__)

handler = XMLRPCHandler('RPC')
handler.connect(app, '/RPC')
     
@app.route("/printing")
def index():
    resolution_sheets = getAllResolutionSheets()
    return render_template("index.html", resolution_sheets=resolution_sheets)


@app.route("/printing/api/resolutionSheet/<int:sheet_id>", methods=["GET"])
def get_resolution_sheet(sheet_id):
    resolution_sheet = session.get(ResolutionSheet, sheet_id)
    if resolution_sheet is None:
        return jsonify({"error": "Resolution sheet not found"}), 404
    return jsonify({
        "id": resolution_sheet.id,
        "exam_id": resolution_sheet.exam_id,
    }), 200

@handler.register
def print_resolution_sheets(exam_id, exam_course, enrolled_student_count):
    output = True
    try:
        documents = []
        for _ in range(enrolled_student_count):
            service_dir = Path(__file__).resolve().parent
            output_dir = service_dir / "resolution_sheets"
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / "exam-{}-{}.pdf".format(
                exam_id,
                uuid4().hex,
            )
            relative_output_path = output_path.relative_to(service_dir)
            resolution_sheet = ResolutionSheet(
                exam_id=exam_id,
                sheet_pdf_file_name=relative_output_path.as_posix(),
            )
            session.add(resolution_sheet)
            session.flush()
            document = generate_resolution_sheets.main(exam_course, resolution_sheet.id)
            documents.append(document)
            document.save(output_path)

            session.commit()
    except Exception as e:
        session.rollback()
        flash("Error generating resolution sheets: {}".format(e), "danger")
        output = False
    finally:
        for document in documents:
            document.close()

    return output


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8002, debug=True)
