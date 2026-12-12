FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY pdf2doc/ ./pdf2doc/

RUN pip install --no-cache-dir .

RUN useradd --create-home --shell /bin/false pdf2doc
USER pdf2doc

WORKDIR /data

ENTRYPOINT ["pdf2doc"]
