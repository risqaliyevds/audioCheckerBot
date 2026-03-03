FROM python:3.11-slim

# Install system dependencies for audio processing and compilation
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create directories
RUN mkdir -p /tmp/audio_checker /app/credentials

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV TEMP_DOWNLOAD_PATH=/tmp/audio_checker

# Run the bot
CMD ["python", "main.py"]
