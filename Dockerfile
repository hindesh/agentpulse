FROM python:3.11-slim

WORKDIR /agentpulse

# Install dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/
COPY static/ ./static/

# Default: mock mode (no API keys required)
ENV LLM_PROVIDER=
ENV LANGFUSE_PUBLIC_KEY=
ENV LANGFUSE_SECRET_KEY=
ENV LANGFUSE_HOST=https://cloud.langfuse.com

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
