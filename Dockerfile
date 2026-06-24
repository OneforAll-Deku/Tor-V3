FROM python:3.11-slim

# Create a non-root user for security
RUN useradd -r -s /bin/false -d /app appuser

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY app.py .
COPY templates/ templates/
COPY static/ static/

# Create data directory and set ownership
RUN mkdir -p data && chown -R appuser:appuser /app

USER appuser

EXPOSE 5000

# 2 workers, 300s timeout (for large file uploads)
CMD ["gunicorn", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "2", \
     "--timeout", "300", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "app:app"]
