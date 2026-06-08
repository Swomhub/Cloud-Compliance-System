# Multi-stage production Dockerfile for Django frontend
FROM python:3.11-slim

# Set environment system variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Install django packages and Gunicorn production web server
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir django requests gunicorn

# Copy frontend codebase
COPY . /app/

# Expose Django default server port
EXPOSE 8080

# Start Gunicorn server (production WSGI HTTP server)
CMD ["gunicorn", "cloudguard.wsgi:application", "--bind", "0.0.0.0:8080"]
