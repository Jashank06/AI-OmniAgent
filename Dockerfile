# Dockerfile for OmniAgent Promotion System
# Multi-arch compatible (linux/amd64, linux/arm64)

FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Set working directory
WORKDIR /app

# Install system dependencies
# build-essential for some python packages
# libmagic-dev for file type detection
# Playwright dependencies for chromium
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libmagic-dev \
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2 \
    && rm -rf /var/lib/apt/lists/*

# Copy only requirements first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browser (Chromium only)
RUN playwright install chromium

# Copy the rest of the application
# We ensure marketing_images directory exists and is preserved
COPY . .

# Ensure necessary directories exist
RUN mkdir -p marketing_images/archived logs

# Start the automated scheduler daemon
CMD ["python", "omni_scheduler.py"]
