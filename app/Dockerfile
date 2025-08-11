FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py /app/server.py

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "server:app", "--workers", "2", "--threads", "4", "--timeout", "60"]