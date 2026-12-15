import csv
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen


TABLE = "python_inventory"
ENDPOINT = os.environ.get("CEFAS_URL", "http://127.0.0.1:8080").rstrip("/")


def post(path, payload, *, table_exists_ok=False):
    request = Request(
        ENDPOINT + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=3) as response:
            return json.loads(response.read())
    except HTTPError as error:
        with error:
            if table_exists_ok and error.code == 409:
                return None
            detail = error.read().decode(errors="replace").strip()
        raise RuntimeError(f"{path}: HTTP {error.code} {detail}") from error


def seed():
    source = Path(__file__).with_name("inventory.csv")
    with source.open(encoding="utf-8", newline="") as file:
        operations = [
            {"op": "put", "item": {
                "sku": {"S": row["sku"]},
                "name": {"S": row["name"]},
                "quantity": {"N": str(int(row["quantity"]))},
            }}
            for row in csv.DictReader(file)
        ]
    post("/v1/tables", {"name": TABLE, "keySchema": {"pk": "sku"}}, table_exists_ok=True)
    post("/v1/BatchWriteItem", {"table": TABLE, "ops": operations})


def lookup(sku):
    result = post("/v1/PartiQL", {
        "Statement": f"SELECT * FROM {TABLE} WHERE sku = ?",
        "Parameters": [{"S": sku}],
    })
    return result.get("rows", [])


class InventoryHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        target = urlsplit(self.path)
        if target.path != "/inventory":
            self.send_error(404)
            return
        sku = parse_qs(target.query).get("sku", ["PEN-01"])[0]
        try:
            body = json.dumps(lookup(sku)).encode()
        except (OSError, URLError, RuntimeError, ValueError) as error:
            self.log_error("Inventory lookup failed: %s", error)
            self.send_error(503, "CefasDB read failed")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    seed()
    sku = sys.argv[1] if len(sys.argv) > 1 else "PEN-01"
    if sku == "--serve":
        with ThreadingHTTPServer(("0.0.0.0", 8080), InventoryHandler) as server:
            print("Serving inventory on :8080", flush=True)
            server.serve_forever()
    else:
        print(json.dumps(lookup(sku)))


if __name__ == "__main__":
    try:
        main()
    except (OSError, URLError, RuntimeError, ValueError, KeyError) as error:
        sys.exit(str(error))
