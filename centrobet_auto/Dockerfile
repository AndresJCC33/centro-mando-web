FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && playwright install --with-deps --only-shell chromium
COPY . .
ENV CENTROBET_DB=/datos/centrobet.db PYTHONUNBUFFERED=1
VOLUME /datos
CMD ["python", "-m", "centrobet", "correr"]
