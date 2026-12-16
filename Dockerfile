FROM python:3.13-alpine
WORKDIR /app
COPY app.py test_app.py ./
RUN python -m unittest -q && rm -rf __pycache__
USER 65532:65532
EXPOSE 8085
ENTRYPOINT ["python", "app.py"]
