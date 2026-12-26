FROM python:3.13-slim
WORKDIR /app
ENV PORT=8080 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY model.py .
RUN python model.py && chmod -R a+rX .models
COPY app.py checker.py statements.py documents.py ./
COPY web ./web
USER 65534
CMD ["python", "app.py", "serve"]
