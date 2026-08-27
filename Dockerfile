FROM python:3.12-slim AS backend
WORKDIR /app
COPY backend/pyproject.toml ./backend/
RUN pip install --no-cache-dir ./backend
COPY backend ./backend
COPY sample_ecosystem ./sample_ecosystem
COPY evaluation ./evaluation
WORKDIR /app/backend
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
