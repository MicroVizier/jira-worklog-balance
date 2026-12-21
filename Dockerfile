FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt tzdata

COPY main.py .
USER 10001:10001
ENTRYPOINT ["python", "-B", "main.py"]
