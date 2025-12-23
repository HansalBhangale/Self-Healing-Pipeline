# Use a lightweight Python image
FROM python:3.11-slim

# Set the directory where our code will live
WORKDIR /app

# Copy requirements file first (for better Docker layer caching)
COPY requirements.txt .

# Install all dependencies from requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy our app.py into the container
COPY app.py .

# Expose the port the app runs on
EXPOSE 8000

# Start the server
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]