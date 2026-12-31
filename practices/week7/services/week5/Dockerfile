FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.110,<1" "uvicorn[standard]>=0.27,<1"
COPY app ./app
COPY data ./data
RUN useradd --create-home --uid 10005 appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.mock_jira:app", "--host", "0.0.0.0", "--port", "8000"]
