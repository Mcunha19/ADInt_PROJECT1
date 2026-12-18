import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Optional
from uuid import uuid4

from flask import Flask, jsonify, request
from werkzeug.exceptions import BadRequest


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

LOG_FILE = Path(
    os.environ.get(
        "LOG_FILE",
        str(Path(__file__).resolve().parent / "accesses.jsonl"),
    )
)
LOG_LOCK = Lock()

class AccessEvent:
    def __init__(
        self,
        client: str,
        server: str,
        endpoint: str,
        method: Optional[str] = None,
        status_code: Optional[int] = None,
        user_id: Optional[int] = None,
        resource: Optional[str] = None,
        timestamp: Optional[str] = None,
        tracking_id: Optional[str] = None,
    ):
        self.client = client
        self.server = server
        self.endpoint = endpoint
        self.method = method
        self.status_code = status_code
        self.user_id = user_id
        self.resource = resource
        self.timestamp = timestamp
        self.tracking_id = tracking_id
        if self.timestamp is None:
            self.timestamp = (
                datetime.now(timezone.utc)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z")
            )
        self._validate()

    def _validate(self):
        for field in ("user_id", "status_code"):
            value = getattr(self, field)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int)
            ):
                raise ValueError("{} has an invalid value.".format(field))

    def to_json_line(self):
        return json.dumps(
            {
                "timestamp": self.timestamp,
                "client": self.client,
                "server": self.server,
                "endpoint": self.endpoint,
                "method": self.method,
                "status_code": self.status_code,
                "user_id": self.user_id,
                "resource": self.resource,
                "tracking_id": self.tracking_id,
            },
            ensure_ascii=False,
            allow_nan=False,
        ) + "\n"


@app.route("/log/api/log", methods=["POST"])
def append_log():
    try:
        data = request.get_json()
    except BadRequest:
        return jsonify({"error": "Request body is not valid JSON."}), 400

    try:
        event = AccessEvent(**data)
    except TypeError:
        return jsonify({"error": "The event contains missing or unsupported fields."}), 400
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_LOCK:
            with LOG_FILE.open("a", encoding="utf-8") as log_file:
                log_file.write(event.to_json_line())
    except OSError:
        app.logger.exception("Could not append access event to %s", LOG_FILE)
        return jsonify({"error": "Could not store the access event."}), 500

    return jsonify({"status": "logged"}), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8006, debug=True)