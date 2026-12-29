FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Create database directory
RUN mkdir -p /app/database

# Copy the complete bot project, including assets and cogs
COPY . .

# Create non-root user
RUN useradd --create-home bot \
    && chown -R bot:bot /app

# Run as non-root
USER bot

# Start the bot
CMD ["python", "main.py"]
