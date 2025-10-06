# Aletheia AI Backend - Production Docker Image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    libmagic1 \
    libmagic-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Create non-root user FIRST (before copying files)
RUN useradd -m -u 1000 aletheia

# Copy application code with proper ownership
COPY --chown=aletheia:aletheia . .

# Create necessary directories with correct ownership and permissions
RUN mkdir -p logs uploads instance parc_rules && \
    chown -R aletheia:aletheia logs uploads instance parc_rules && \
    chmod 755 logs uploads instance parc_rules

# Switch to non-root user
USER aletheia

# Verify permissions (fail build if not writable)
RUN test -w /app/logs && \
    test -w /app/uploads && \
    test -w /app/instance

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:5000/api/health', timeout=5)" || exit 1

# Default command (can be overridden in docker-compose)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--timeout", "120", "run:app"]
