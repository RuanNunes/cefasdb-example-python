"""Product CRUD REST API backed by CefasDB, using only the Python standard library."""

import json
import os
import re
import signal
import socket
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

TABLE = "products"
ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
MAX_PRICE_CENTS = 1_000_000_000
MAX_NAME_LENGTH = 200
MAX_BODY_BYTES = 64 * 1024
CEFAS_URL = os.environ.get("CEFAS_URL", "http://127.0.0.1:8080").rstrip("/")


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def invalid():
    return ApiError(400, "Invalid product")


def not_found():
    return ApiError(404, "Product not found")


def cefas(path, payload):
    request = urllib.request.Request(
        CEFAS_URL + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        error.close()
        return error.code, None
    except (OSError, ValueError) as error:
        print(f"CefasDB {path} failed: {error}", file=sys.stderr)
        raise ApiError(502, "CefasDB request failed") from error


def unexpected(status):
    return ApiError(502, f"CefasDB returned HTTP {status}")


def key(product_id):
    return {"id": {"S": product_id}}


def write(product, condition):
    status, _ = cefas("/v1/PutItem", {
        "table": TABLE,
        "condition": condition,
        "item": {
            "id": {"S": product["id"]},
            "name": {"S": product["name"]},
            "priceCents": {"N": str(product["priceCents"])},
        },
    })
    if status not in (200, 412):
        raise unexpected(status)
    return status == 200


def read_product(product_id):
    status, body = cefas("/v1/GetItem", {"table": TABLE, "key": key(product_id), "consistency": "strong"})
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("found"), bool):
        raise unexpected(status)
    if not body["found"]:
        raise not_found()
    try:
        item = body["item"]
        return {"id": product_id, "name": item["name"]["S"], "priceCents": int(item["priceCents"]["N"])}
    except (KeyError, TypeError, ValueError) as error:
        raise ApiError(502, "Invalid stored product") from error


def delete_product(product_id):
    status, _ = cefas("/v1/DeleteItem", {"table": TABLE, "key": key(product_id), "condition": "attribute_exists(id)"})
    if status == 412:
        raise not_found()
    if status != 200:
        raise unexpected(status)


def parse_product(fields, product_id=None):
    if not isinstance(fields, dict):
        raise invalid()
    if product_id is None:
        product_id = fields.get("id")
    name = fields.get("name")
    price = fields.get("priceCents")
    if (not isinstance(product_id, str) or not ID.fullmatch(product_id)
            or not isinstance(name, str) or not name.strip() or len(name) > MAX_NAME_LENGTH
            or type(price) is not int or not 0 <= price <= MAX_PRICE_CENTS):
        raise invalid()
    return {"id": product_id, "name": name, "priceCents": price}


def create_table():
    status, _ = cefas("/v1/tables", {"name": TABLE, "keySchema": {"pk": "id"}})
    if status not in (201, 409):
        raise RuntimeError(f"CefasDB table creation returned HTTP {status}")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        # Headers and body are written separately; without this, Nagle's algorithm adds ~40 ms per keep-alive response.
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def log_message(self, format, *args):
        pass

    def send(self, status, body=None, headers=()):
        payload = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        if status != 204:
            self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def read_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY_BYTES:
            self.close_connection = True
            raise invalid()
        self.body = self.rfile.read(length)

    def read_json(self):
        try:
            return json.loads(self.body)
        except ValueError as error:
            raise invalid() from error

    def product_id(self, path):
        product_id = unquote(path.removeprefix("/products/"))
        if not ID.fullmatch(product_id):
            raise not_found()
        return product_id

    def dispatch(self, action, has_body=False):
        try:
            if has_body:
                self.read_body()
            action(urlsplit(self.path).path)
        except ApiError as error:
            self.send(error.status, {"error": str(error)})

    def do_GET(self):
        self.dispatch(self.get)

    def do_POST(self):
        self.dispatch(self.post, has_body=True)

    def do_PUT(self):
        self.dispatch(self.put, has_body=True)

    def do_DELETE(self):
        self.dispatch(self.delete)

    def get(self, path):
        if path == "/readyz":
            try:
                with urllib.request.urlopen(CEFAS_URL + "/readyz", timeout=3):
                    return self.send(204)
            except OSError:
                return self.send(503, {"error": "CefasDB is not ready"})
        if not path.startswith("/products/"):
            raise ApiError(404, "Not found")
        self.send(200, read_product(self.product_id(path)))

    def post(self, path):
        if path != "/products":
            raise ApiError(404, "Not found")
        product = parse_product(self.read_json())
        if not write(product, "attribute_not_exists(id)"):
            raise ApiError(409, "Product already exists")
        self.send(201, product, [("Location", f"/products/{product['id']}")])

    def put(self, path):
        if not path.startswith("/products/"):
            raise ApiError(404, "Not found")
        product_id = self.product_id(path)
        product = parse_product(self.read_json(), product_id)
        if not write(product, "attribute_exists(id)"):
            raise not_found()
        self.send(200, product)

    def delete(self, path):
        if not path.startswith("/products/"):
            raise ApiError(404, "Not found")
        delete_product(self.product_id(path))
        self.send(204)


def main():
    create_table()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8085"))
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    print(f"Listening on http://{host}:{port}", file=sys.stderr, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
