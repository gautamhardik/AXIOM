FROM python:3.10-slim

WORKDIR /app

# Install OS dependencies for SQLite and build
RUN apt-get update && apt-get install -y gcc sqlite3 libsqlite3-dev

COPY pyproject.toml /app/
RUN pip install -e .

COPY . /app/

ENV PYTHONPATH=/app
ENV AGENT_MODE=fallback

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
