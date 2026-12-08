FROM python:3.12-slim

WORKDIR /app

# Install dependencies first so Docker can cache this layer between code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1 \
    PORT=8000
EXPOSE 8000

# Flask's built-in server is for development only; gunicorn is a production
# server. Shell form so $PORT (set by the host) is expanded.
CMD gunicorn --bind 0.0.0.0:$PORT --workers 2 app:app
