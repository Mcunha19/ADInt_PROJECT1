import csv
from sqlalchemy import Column, ForeignKey, Integer, String, Table, UniqueConstraint, create_engine
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.orm import sessionmaker
from werkzeug.security import generate_password_hash, check_password_hash
import os

# SQL access layer initialization
DATABASE_FILE = "userDB.sqlite"
db_exists = False
if os.path.exists(DATABASE_FILE):
    db_exists = True
    print("\t database already exists")

engine = create_engine('sqlite:///%s'%(DATABASE_FILE), echo=False) #echo = True shows all SQL calls

Base = declarative_base()

#Declaration of data
user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", ForeignKey("user.id"), primary_key=True),
    Column("role_id", ForeignKey("role.id"), primary_key=True),
)

class User(Base):
    __tablename__ = "user"
    id = Column(Integer, primary_key=True)
    username = Column(String(256), unique=True, nullable=False)
    name = Column(String(256), nullable=False)

    roles = relationship("Role", secondary=user_roles, back_populates="users")
    local_credential = relationship("LocalCredential", back_populates="user", uselist=False)
    oauth_identities = relationship("OAuthIdentity", back_populates="user")

class Role(Base):
    __tablename__ = "role"
    id = Column(Integer, primary_key=True)
    name = Column(String(32), unique=True, nullable=False)

    users = relationship("User", secondary=user_roles, back_populates="roles")

def newUser(username, name):
    user = User(username = username, name = name)
    session.add(user)
    session.commit()

def listUsers():
    return session.query(User).all()

def getUsersByRole(role):
    return session.query(User).filter(User.roles.any(Role.name == role)).all()

def newRole(name):
    session.add(Role(name = name))
    session.commit()

def listRoles():
    return session.query(Role).all()

def newUserRole(user_id, role_id):
    user = session.query(User).filter(User.id == user_id).one()
    role = session.query(Role).filter(Role.id == role_id).one()
    user.roles.append(role)
    session.commit()

class LocalCredential(Base):
    __tablename__ = "local_credential"
    user_id = Column(Integer, ForeignKey("user.id"), primary_key=True)
    password_hash = Column(String(256), nullable=False)

    user = relationship("User", back_populates="local_credential")

def newLocalCredential(user_id, password):
    password_hash = generate_password_hash(password)
    local_credential = LocalCredential(user_id = user_id, password_hash = password_hash)
    session.add(local_credential)
    session.commit()

class OAuthIdentity(Base):
    __tablename__ = "oauth_identity"
    __table_args__ = (UniqueConstraint("issuer", "subject"),) #Unicidade do par (issuer, subject) para garantir que não há dois subjects iguais para o MESMO issuer
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    issuer = Column(String(256), nullable=False)
    subject = Column(String(256), nullable=False)

    user = relationship("User", back_populates="oauth_identities")

def newOAuthIdentity(user_id, issuer, subject):
    oauth_identity = OAuthIdentity(user_id = user_id, issuer = issuer, subject = subject)
    session.add(oauth_identity)
    session.commit()


Base.metadata.create_all(engine) #Create tables for the data models

Session = sessionmaker(bind=engine)
session = Session()

from flask import Flask, render_template, request, jsonify
app = Flask(__name__)
     
@app.route("/user")
def index():
    return render_template("index.html")

@app.route("/user/listUsers", methods=['GET'])
def listUsers():
    users = session.query(User).all()
    return render_template("listUsers.html", users=users)

@app.route("/user/addUser", methods=['GET', 'POST'])
def addUser():
    if request.method == 'POST':
        username = request.form['username']
        name = request.form['name']
        password = request.form['password']
        role = request.form['role']
        newUser(username, name)
        if password is not None and password != "":
            newLocalCredential(user_id=session.query(User).filter(User.username == username).first().id, password=password)
        if role is not None and role != "":
            newUserRole(user_id=session.query(User).filter(User.username == username).first().id, role_id=session.query(Role).filter(Role.name == role).first().id)
    return render_template(
        "addUser.html",
        role_names=[role.name for role in listRoles()],
    )

@app.route("/user/addBulkUsers", methods=['GET', 'POST'])
def addBulkUsers():
    if request.method == 'POST':
        uploaded_file = request.files["csv_file"]
        reader = csv.DictReader(uploaded_file.read().decode("utf-8-sig").splitlines())
        for row in reader:
            session.add(User(name=row["name"], password=row["password"], role=row["role"]))
        session.commit()
    return render_template("addBulkUsers.html")

@app.route("/user/api/authenticate/local", methods=['POST'])
def authenticate_local():
    username = request.json.get("username")
    user = session.query(User).filter(User.username == username).first()
    if user is None:
        return "User not found", 404
    local_credential = session.query(LocalCredential).filter(LocalCredential.user_id == user.id).first()
    if local_credential is None:
        return "User credentials not found", 404
    password = request.json.get("password")
    if not check_password_hash(local_credential.password_hash, password):
        return "Invalid password", 401
    return jsonify({
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "roles": [role.name for role in user.roles]
        }), 200

@app.route("/user/api/authenticate/oauth/<issuer>", methods=['POST'])
def authenticate_issuer(issuer):
    subject = request.json.get("subject")
    oauth_identity = session.query(OAuthIdentity).filter(OAuthIdentity.issuer == issuer, OAuthIdentity.subject == subject).first()
    if oauth_identity is None:
        return "OAuth identity not found", 404
    user = session.query(User).filter(User.id == oauth_identity.user_id).first()
    if user is None:
        return "User not found", 404
    return jsonify({
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "roles": [role.name for role in user.roles]
        }), 200

@app.route("/user/api/users/professor", methods=["GET"])
def get_professors():
    professors = getUsersByRole("professor")
    return jsonify([{
        "id": professor.id,
        "username": professor.username,
        "name": professor.name,
    } for professor in professors]), 200


@app.route("/user/api/user/<int:user_id>", methods=["GET"])
def get_user_profile(user_id):
    user = session.query(User).filter(User.id == user_id).first()
    if user is None:
        return jsonify({"error": "User not found"}), 404
    return jsonify({
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "roles": [role.name for role in user.roles],
    }), 200

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8000, debug=True)
