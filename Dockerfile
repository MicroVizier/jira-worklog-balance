FROM python:3.13-slim

LABEL org.opencontainers.image.title="Jira Worklog Balance" \
      org.opencontainers.image.description="Calculate monthly working time balance from Jira worklogs." \
      org.opencontainers.image.authors="Martin Caslava" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt tzdata

COPY main.py .
USER 10001:10001
ENTRYPOINT ["python", "main.py"]
