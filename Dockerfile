FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy the complete bot project, including assets and cogs
COPY . .

# Start the bot
CMD ["python", "main.py"]
