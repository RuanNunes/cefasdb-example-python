# CefasDB + Python: inventory import

A Python CLI that loads sample stock from `inventory.csv` into [CefasDB](https://github.com/CefasDB/cefasdb-core) with `BatchWriteItem`, then looks up a SKU using a parameterized PartiQL statement. It uses the Python standard library only.

## Run with Docker Compose

With Docker and Compose running, from this project directory:

```sh
docker compose up -d --build --wait
curl -fsS 'http://127.0.0.1:8085/inventory?sku=PEN-01'
curl -fsS 'http://127.0.0.1:8085/inventory?sku=UNKNOWN'
```

Compose starts the app after CefasDB passes `/readyz`. The app imports the CSV on startup and stays running. Its health check runs a PartiQL lookup against CefasDB. Set `APP_PORT` to change the host port. Stop with `docker compose down`; data remains in the named volume. `docker compose down -v` also deletes that data.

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
