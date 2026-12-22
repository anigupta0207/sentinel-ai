FROM python:3.12-slim
WORKDIR /app/sentinel
RUN pip install --no-cache-dir 'fastapi>=0.115,<1' 'uvicorn>=0.30,<1'
COPY config.py ./
COPY backend ./backend
COPY frontend/dist ./frontend/dist
USER 65534:65534
CMD ["python","-m","uvicorn","backend.api:app","--host","0.0.0.0","--port","8014","--no-access-log"]
