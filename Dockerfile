FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent agent
COPY data data
COPY docs docs
RUN useradd --create-home app && mkdir runs && chown app runs
USER app
VOLUME /app/runs
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/jobs', timeout=4)"
CMD ["uvicorn", "agent.app:app", "--host", "0.0.0.0", "--port", "8000"]
