FROM python:3.13-alpine
WORKDIR /app
COPY import_inventory.py inventory.csv ./
USER 65532:65532
ENTRYPOINT ["python", "import_inventory.py"]
