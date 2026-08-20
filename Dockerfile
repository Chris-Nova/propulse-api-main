FROM python:3.11-slim

ARG DJANGO_SETTINGS_MODULE

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=propulse.settings.production

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-client \
        build-essential \
        libpq-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir --progress-bar on -r requirements.txt

# Copy project
COPY . /app/

# Create static and media directories with proper permissions
RUN mkdir -p /app/static /app/media /app/staticfiles

# Note: collectstatic is run at runtime via docker-compose, not during build
# This avoids needing environment variables during Docker build

# Create non-root user
RUN adduser --disabled-password --gecos '' appuser
RUN chown -R appuser:appuser /app
USER appuser

# Expose ports (7000 for HTTP, 8001 for WebSocket)
EXPOSE 7000 8001

# Default command (can be overridden in docker-compose)
CMD ["python", "manage.py", "runserver", "0.0.0.0:7000"]