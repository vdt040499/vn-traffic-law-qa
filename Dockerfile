FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Hugging Face sẽ đặt env PORT (mặc định 7860)
ENV PORT=7860

EXPOSE ${PORT}

# Chạy FastAPI app
CMD ["sh", "-c", "uvicorn src.traffic_law_qa.ui.api:app --host 0.0.0.0 --port ${PORT}"]