# Multi-stage build for FastAPI backend
FROM python:3.11-slim as builder

# Set environment system variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Install only essential build tools (needed for numpy, pandas, scikit-learn)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install python requirements in builder stage
COPY requirements.txt .
RUN pip install --user --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --user --no-cache-dir -r requirements.txt

# Runtime stage - minimal image
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Copy only installed packages from builder
COPY --from=builder /root/.local /root/.local

# Update PATH to use user-installed packages
ENV PATH=/root/.local/bin:$PATH

# Copy backend codebase
COPY . /app/

# Expose FastAPI default port
EXPOSE 8000

# Start FastAPI server using uvicorn production wrapper
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
