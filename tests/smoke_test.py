"""Small end-to-end check for a local TaskManager API and a disposable database."""

import argparse
import json
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(port):
    base = f"http://127.0.0.1:{port}"
    # Use a direct loopback connection and never follow a redirect with test tokens.
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(method, path, *, payload=None, bearer=None, expected=200, quiet=False):
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            with opener.open(
                Request(base + path, data=data, headers=headers, method=method), timeout=5
            ) as response:
                status, body = response.status, response.read()
        except HTTPError as error:
            status = error.code
            error.close()
            body = b""
        require(status == expected, f"{method} {path}: expected HTTP {expected}, got {status}")
        if not quiet:
            print(f"PASS {method} {path} -> {status}", flush=True)
        return json.loads(body) if body else None

    swagger = "/swagger/v1/swagger.json"
    deadline = time.monotonic() + 60
    while True:
        try:
            spec = request("GET", swagger, quiet=True)
            break
        except (URLError, ConnectionError, TimeoutError, RuntimeError) as error:
            if time.monotonic() >= deadline:
                raise RuntimeError("The local API did not become ready") from error
            time.sleep(0.5)
    require("/api/User/Login" in spec["paths"], "Swagger is missing the login endpoint")
    print("PASS Swagger exposes the login route", flush=True)

    run_id = secrets.token_hex(6)
    email = f"smoke-{run_id}@example.test"
    password = "TestOnly!2" + secrets.token_hex(12)
    header = f"Smoke project {run_id}"
    task = f"Smoke task {run_id}"

    request("GET", "/api/Project", expected=401)
    request("POST", "/api/User/Register", payload={
        "userName": f"smoke{run_id}", "email": email, "password": password,
        "firstName": "Smoke", "lastName": "Test",
    })
    login = request("POST", "/api/User/Login", payload={"email": email, "password": password})
    token = login["token"]["accessToken"]
    refresh = login["refreshToken"]
    require(token and refresh, "Login did not return both tokens")

    request("POST", "/api/Project", bearer=token, payload={
        "header": header, "description": "Disposable database test",
    })
    projects = request("GET", "/api/Project", bearer=token)
    project = next((p for p in projects if p["header"] == header), None)
    require(project is not None, "The created project is missing from the list")
    project_id = project["id"]

    request("POST", f"/api/Project/{project_id}/Tasks", bearer=token,
            payload=[{"description": task}])
    details = request("GET", f"/api/Project/ProjectInfo/{project_id}", bearer=token)
    require(any(t["description"] == task for t in details["tasks"]), "The created task was not read back")

    renewed = request("POST", "/api/User/RefreshToken", payload={"refreshToken": refresh})
    require(renewed["refreshToken"] and renewed["refreshToken"] != refresh,
            "The refresh token was not rotated")
    request("GET", "/api/Project", bearer=renewed["accessToken"]["accessToken"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080, help="Local API port")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    verify(args.port)
