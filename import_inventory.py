import csv
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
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
        with urlopen(request, timeout=5) as response:
            return json.loads(response.read())
    except HTTPError as error:
        with error:
            if table_exists_ok and error.code == 409:
                return None
            detail = error.read().decode(errors="replace").strip()
        raise RuntimeError(f"{path}: HTTP {error.code} {detail}") from error


def main():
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
    sku = sys.argv[1] if len(sys.argv) > 1 else "PEN-01"
    result = post("/v1/PartiQL", {
        "Statement": f"SELECT * FROM {TABLE} WHERE sku = ?",
        "Parameters": [{"S": sku}],
    })
    print(json.dumps(result.get("rows", [])))


if __name__ == "__main__":
    try:
        main()
    except (OSError, URLError, RuntimeError, ValueError, KeyError) as error:
        sys.exit(str(error))
