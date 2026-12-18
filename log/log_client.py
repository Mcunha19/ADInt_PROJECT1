import logging
from typing import Optional
from urllib.parse import urlsplit
from uuid import uuid4

import requests


LOG_SERVICE_URL = "http://127.0.0.1:8006"
LOG_REQUEST_TIMEOUT = 2
logger = logging.getLogger(__name__)


def send_access_log(
    client: str,
    server: str,
    endpoint: str,
    method: Optional[str] = None,
    status_code: Optional[int] = None,
    user_id: Optional[int] = None,
    resource: Optional[str] = None,
    tracking_id: Optional[str] = None,
) -> bool:
    event = {
        "client": client,
        "server": server,
        "endpoint": endpoint,
        "method": method,
        "status_code": status_code,
        "user_id": user_id,
        "resource": resource,
        "tracking_id": tracking_id,
    }

    try:
        response = requests.post(
            LOG_SERVICE_URL + "/log/api/log",
            json=event,
            timeout=LOG_REQUEST_TIMEOUT,
        )
    except requests.RequestException:
        logger.exception("Could not send access log to the Log Service")
        return False

    if response.status_code != 201:
        logger.error(
            "Log Service rejected access event with status %s",
            response.status_code,
        )
        return False

    return True


def logged_request(
    method: str,
    url: str,
    *,
    client: str,
    server: str,
    user_id: Optional[int] = None,
    resource: Optional[str] = None,
    **request_kwargs,
):
    endpoint = urlsplit(url).path or "/"
    headers = request_kwargs.get("headers") or {}
    tracking_id = headers.get("X-Tracking-ID") or uuid4().hex
    request_kwargs["headers"] = {**headers, "X-Tracking-ID": tracking_id}

    try:
        response = requests.request(method, url, **request_kwargs)
    except requests.RequestException:
        send_access_log(
            client=client,
            server=server,
            endpoint=endpoint,
            method=method.upper(),
            status_code=None,
            user_id=user_id,
            resource=resource,
            tracking_id=tracking_id,
        )
        raise

    send_access_log(
        client=client,
        server=server,
        endpoint=endpoint,
        method=method.upper(),
        status_code=response.status_code,
        user_id=user_id,
        resource=resource,
        tracking_id=tracking_id,
    )
    return response
