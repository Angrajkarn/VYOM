FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 VYOM_DB=/data/vyom.db
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 vyom && mkdir /data && chown vyom /data
COPY --chown=vyom:vyom apps apps
COPY --chown=vyom:vyom packages packages
COPY --chown=vyom:vyom connectors connectors
USER vyom
HEALTHCHECK --interval=20s --timeout=4s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready')"
CMD ["python","-m","uvicorn","apps.api.main:app","--host","0.0.0.0","--port","8080","--no-access-log"]
