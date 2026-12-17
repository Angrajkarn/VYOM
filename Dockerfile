FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 AETHER_DB=/data/aether.db
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 aether && mkdir /data && chown aether /data
COPY --chown=aether:aether apps apps
COPY --chown=aether:aether packages packages
COPY --chown=aether:aether connectors connectors
USER aether
HEALTHCHECK --interval=20s --timeout=4s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready')"
CMD ["python","-m","uvicorn","apps.api.main:app","--host","0.0.0.0","--port","8080","--no-access-log"]
