# CefasDB + Python: inventory import

A Python CLI that loads sample stock from `inventory.csv` into [CefasDB](https://github.com/CefasDB/cefasdb-core) with `BatchWriteItem`, then looks up a SKU using a parameterized PartiQL statement. It uses the Python standard library only.

## Run with Docker Compose

With Docker and Compose running, from this project directory:

```sh
docker compose up --build
```

The app waits for CefasDB to pass `/readyz`, imports the CSV, prints the `PEN-01` result and exits with code 0. The database stays running. Stop with `docker compose down`; data remains in the named volume. `docker compose down -v` also deletes that data. To look up another SKU after starting the stack, run `docker compose run --rm app UNKNOWN`.

The database image uses the checksum-verified CefasDB v0.9.4 release binary (Linux amd64/arm64), persistent storage, and a durable single-node profile inspired by CefasDB's `deploy/docker-compose.yml`. The database is only available on the Compose network.

## Run without Docker

Requires Python 3.10+. Download the `cefas-server` binary for your platform from the [CefasDB v0.9.4 release](https://github.com/CefasDB/cefasdb-core/releases/tag/v0.9.4) and start it in a separate terminal (Linux x86-64 shown):

```sh
chmod +x cefas-server-linux-amd64
./cefas-server-linux-amd64 -data ./demo-data -http 127.0.0.1:8080
```

```sh
python3 import_inventory.py PEN-01
python3 import_inventory.py UNKNOWN
```

Set `CEFAS_URL` to override the database URL. The demo uses `python_inventory`. Running it again replaces the sample records.

Expected: one row containing `sku = PEN-01` and `quantity = 12` for the first command, and `[]` for the second.
