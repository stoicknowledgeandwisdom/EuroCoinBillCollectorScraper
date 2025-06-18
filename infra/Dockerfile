# Use Python 3.11 slim image for security and size optimization
FROM python:3.11-slim-bullseye AS base

# Install system dependencies and security updates
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        wget \
        gnupg \
        ca-certificates \
        && \
    apt-get upgrade -y && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# Create non-root user and group
RUN groupadd -r appgroup --gid=1001 && \
    useradd -r -g appgroup --uid=1001 --home-dir=/app --shell=/bin/bash appuser

# Set up application directory
WORKDIR /app

# Create necessary directories with proper ownership
RUN mkdir -p /app/src /app/data /app/config /app/logs /app/cache && \
    chown -R appuser:appgroup /app

# Install Python dependencies
COPY requirements*.txt ./
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements_scrapers.txt && \
    pip install --no-cache-dir -r requirements_gdpr.txt && \
    pip install --no-cache-dir -r requirements_messaging.txt && \
    pip install --no-cache-dir -r requirements_lead_scoring.txt && \
    # Install additional security and monitoring packages
    pip install --no-cache-dir \
        gunicorn[gevent] \
        uvicorn[standard] \
        prometheus-client \
        sentry-sdk && \
    # Remove pip cache and temporary files
    pip cache purge && \
    find /usr/local -depth \
        \( \
            \( -type d -a \( -name test -o -name tests -o -name idle_test \) \) \
            -o \
            \( -type f -a \( -name '*.pyc' -o -name '*.pyo' \) \) \
        \) -exec rm -rf '{}' +

# Copy application source code
COPY --chown=appuser:appgroup src/ /app/src/
COPY --chown=appuser:appgroup data/ /app/data/

# Create config directory structure
RUN mkdir -p /app/config && \
    chown -R appuser:appgroup /app/config

# Set environment variables
ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Health check script
COPY --chown=appuser:appgroup <<EOF /app/healthcheck.py
#!/usr/bin/env python3
import sys
import socket
import time
import os

def check_health():
    """Basic health check for the application."""
    try:
        # Check if the application is responsive
        # This is a simple check - adjust based on your application
        host = os.getenv('HEALTH_CHECK_HOST', 'localhost')
        port = int(os.getenv('HEALTH_CHECK_PORT', '8000'))
        
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((host, port))
        sock.close()
        
        if result == 0:
            print("Health check passed")
            return True
        else:
            print(f"Health check failed: cannot connect to {host}:{port}")
            return False
            
    except Exception as e:
        print(f"Health check error: {e}")
        return False

if __name__ == "__main__":
    if check_health():
        sys.exit(0)
    else:
        sys.exit(1)
EOF

# Make healthcheck script executable
RUN chmod +x /app/healthcheck.py

# Switch to non-root user
USER appuser:appgroup

# Expose port (application should run on 8000)
EXPOSE 8000

# Set security-focused defaults
LABEL maintainer="EuroCoinCollectorScraper Team" \
      description="Secure Euro Coin Collector Scraper Application" \
      version="1.0" \
      security.scan="enabled"

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python /app/healthcheck.py

# Default command (can be overridden in docker-compose)
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

