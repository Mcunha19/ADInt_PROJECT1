import html
import json
import os
import re
from uuid import uuid4

from flask import Flask, Response, flash, g, redirect, render_template, request, session, url_for, abort
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from oauthlib.oauth2 import WebApplicationClient
import requests
from werkzeug.exceptions import MethodNotAllowed, NotFound
from werkzeug.routing import Map, Rule

from endpoint_policies import ENDPOINT_POLICIES
from log_client import *



# Flask app setup
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)

@app.before_request
def assign_tracking_id():
    tracking_id = session.get("tracking_id")
    if tracking_id is None:
        tracking_id = request.headers.get("X-Tracking-ID") or uuid4().hex
        session["tracking_id"] = tracking_id
    g.tracking_id = tracking_id

USER_SERVICE_URL = "http://127.0.0.1:8000"

class SessionUser(UserMixin):
    def __init__(self, user_id: int, username, name, roles):
        self.id = user_id
        self.username = username
        self.name = name
        self.roles = roles


def session_user_from_json(data):
    user_id = data.get("id")
    username = data.get("username")
    name = data.get("name")
    roles = data.get("roles")
    if (
        isinstance(user_id, bool)
        or not isinstance(user_id, int)
        or not username
        or not name
        or roles is None
    ):
        raise ValueError("Missing or invalid user data")
    return SessionUser(user_id, username, name, roles)


def get_session_user(user_id):
    if not str(user_id).isdigit():
        return None

    try:
        response = logged_request(
            method="GET",
            url="{}/user/api/user/{}".format(USER_SERVICE_URL, user_id),
            client="Proxy",
            server="UserService",
            user_id=None,
            resource="User",
            headers={"X-Tracking-ID": g.tracking_id},
            timeout=5,
        )
    except requests.RequestException:
        abort(503, description="User service is unavailable.")

    if response.status_code == 404:
        return None
    if response.status_code != 200:
        abort(503, description="Could not load user profile.")

    try:
        return session_user_from_json(response.json())
    except ValueError:
        abort(502, description="User service returned an invalid response.")


# User session management setup
# https://flask-login.readthedocs.io/en/latest
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "index"


# OAuth 2 client setup
FENIX_CLIENT_ID = 1695915081466363
FENIX_CLIENT_SECRET = "iUfkcwyo/45Y9r8wG2zrsMfMNj0HijcetUGmwtYrnMZOwPt7wx9IyyH55oTMrRZ1BUmlZYbKSxm784NfgLWdsA=="
client = WebApplicationClient(FENIX_CLIENT_ID)


# Flask-Login reloads the profile from the User Service on each request.
@login_manager.user_loader
def load_user(user_id):
    return get_session_user(user_id)


@app.route("/")
def index():
    accessible_endpoints=get_accessible_endpoints(user=current_user)
    print("Accessible endpoints: ", accessible_endpoints)
    return render_template("index.html", accessible_endpoints=accessible_endpoints)


@app.route("/login/local", methods=["POST"])
def login_local():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    try:
        response = logged_request(
            method="POST",
            url=USER_SERVICE_URL + "/user/api/authenticate/local",
            client="Proxy",
            server="UserService",
            user_id=None,
            resource="User",
            headers={"X-Tracking-ID": g.tracking_id},
            json={"username": username, "password": password},
            timeout=5,
        )
    except requests.RequestException:
        abort(503, description="User service is unavailable.")

    if response.status_code in (401, 404):
        flash("Invalid username or password.", "danger")
        return redirect(url_for("index"))
    if response.status_code != 200:
        abort(502, description="User Service could not authenticate the request.")

    try:
        user = session_user_from_json(response.json())
    except ValueError:
        abort(502, description="User service returned an invalid response.")

    login_user(user)
    return redirect(url_for("index"))


@app.route("/login/fenix")
def login_fenix():
    authorization_endpoint = "https://fenix.tecnico.ulisboa.pt/oauth/userdialog"
    request_uri = client.prepare_request_uri(
        authorization_endpoint,
        redirect_uri=request.base_url + "/callback",
        scope=["openid", "email", "profile"],
    )
    return redirect(request_uri)

@app.route("/login/fenix/callback")
def fenix_callback():
    code = request.args.get("code")
    if not code:
        return "OAuth authorization code is missing.", 400

    token_endpoint = "https://fenix.tecnico.ulisboa.pt/oauth/access_token"
    token_url, headers, body = client.prepare_token_request(
        token_endpoint,
        authorization_response=request.url,
        redirect_url=request.base_url,
        code=code
    )
    token_response = logged_request(
        method="POST",
        url=token_url,
        client="Proxy",
        server="Fenix",
        user_id=None,
        resource="User",
        headers={**headers, "X-Tracking-ID": g.tracking_id},
        data=body,
        auth=(FENIX_CLIENT_ID, FENIX_CLIENT_SECRET),
        timeout=5,
    )
    client.parse_request_body_response(json.dumps(token_response.json()))

    userinfo_endpoint = "https://fenix.tecnico.ulisboa.pt/api/fenix/v1/person"
    uri, headers, body = client.add_token(userinfo_endpoint)
    userinfo_response = logged_request(
        method="GET",
        url=uri,
        client="Proxy",
        server="Fenix",
        user_id=None,
        resource="User",
        headers={**headers, "X-Tracking-ID": g.tracking_id},
        data=body,
        timeout=5,
    )
    if userinfo_response.json().get("username"):
        username = userinfo_response.json()["username"]
        try:
            user_service_response = logged_request(
                method="POST",
                url=USER_SERVICE_URL + "/user/api/authenticate/oauth/fenix",
                client="Proxy",
                server="Fenix",
                user_id=None,
                resource="User",
                headers={"X-Tracking-ID": g.tracking_id},
                json={"subject": username},
                timeout=5,
            )
        except requests.RequestException:
            abort(503, description="User service is unavailable.")

        if user_service_response.status_code != 200:
            return "User not available.", 401
        try:
            user = session_user_from_json(user_service_response.json())
        except ValueError:
            abort(502, description="User service returned an invalid response.")

        login_user(user)
        return redirect(url_for("index"))
    else:
        return "User not available.", 400


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))

@app.route("/private_page")
@login_required
def private_page():
    userinfo_endpoint = "https://fenix.tecnico.ulisboa.pt/api/fenix/v1/person"
    uri, headers, body = client.add_token(userinfo_endpoint)
    userinfo_response = requests.get(uri, headers=headers, data=body)
    return "birth date " + userinfo_response.json()['birthday'] 


SERVICES = {
    "admin": "http://127.0.0.1:8001",
    "user": "http://127.0.0.1:8000",
    "printing": "http://127.0.0.1:8002",
    "correction": "http://127.0.0.1:8003",
    "examPresence": "http://127.0.0.1:8004",
    "grade": "http://127.0.0.1:8005"
}

endpoint_map = Map([
    Rule(
        policy["path"],
        endpoint=str(index),
        methods=policy["methods"],
        strict_slashes=False,
    )
    for index, policy in enumerate(ENDPOINT_POLICIES)
])

def get_accessible_endpoints(user):
    if not user.is_authenticated:
        return []

    user_roles = set(user.roles)
    endpoints = [
        {"path": policy["path"], "label": policy["label"]}
        for policy in ENDPOINT_POLICIES
        if policy.get("button")
        and "GET" in policy["methods"]
        and user_roles.intersection(policy["roles"])
    ]
    return endpoints

def authorize_proxy_request():
    try:
        endpoint_id, _ = endpoint_map.bind("").match(
            request.path,
            method=request.method,
        )
    except NotFound:
        abort(404)
    except MethodNotAllowed:
        abort(405)

    policy = ENDPOINT_POLICIES[int(endpoint_id)]
    if not set(current_user.roles).intersection(policy["roles"]):
        abort(403)

    return policy

@app.route("/<service>", defaults={"path": ""}, methods=["GET", "POST"])
@app.route("/<service>/<path:path>", methods=["GET", "POST"])
@login_required
def proxy_service(service, path):
    service_url = SERVICES.get(service)
    if service_url is None:
        abort(404)

    print("PATH: " + request.path)
    authorize_proxy_request()

    url = service_url + "/" + service + ("/" + path if path else "")
    files = {
        name: (file.filename, file.stream, file.mimetype)
        for name, file in request.files.items()
    }

    try:
        upstream = logged_request(
            method=request.method,
            url=url,
            client="Browser",
            server="Proxy",
            user_id=current_user.id if current_user.is_authenticated else None,
            params=request.args,
            data=request.form,
            files=files or None,
            headers={
                "X-Forwarded-Prefix": "/" + service,
                "X-Tracking-ID": g.tracking_id,
                "X-User-ID": str(current_user.id) if current_user.is_authenticated else None
            },
            timeout=30,
            allow_redirects=False,
        )
    except requests.RequestException:
        app.logger.exception("Could not reach service '%s'", service)
        abort(502)

    headers = {}
    for name in ("Content-Type", "Content-Disposition", "Location"):
        if name in upstream.headers:
            headers[name] = upstream.headers[name]

    return Response(upstream.content, status=upstream.status_code, headers=headers)


# Authentication data is owned by the User Service.
if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000, ssl_context="adhoc")