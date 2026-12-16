FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LAB_BIND_HOST=0.0.0.0 LAB_TRUST_PROXY=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade pip==26.2 \
 && python -m pip install --no-cache-dir -r requirements.txt
COPY api.py policy.py ./
USER 10001:10001
EXPOSE 8081
HEALTHCHECK --interval=15s --timeout=3s CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8081/health', timeout=2)"]
CMD ["python","api.py"]
