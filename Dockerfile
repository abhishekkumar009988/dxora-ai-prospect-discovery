FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN addgroup --system service && adduser --system --ingroup service service
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
USER service
EXPOSE 4000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:4000/health",timeout=3)' || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "4000", "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"]
