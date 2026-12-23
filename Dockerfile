# Stage 1: Build the React + Vite frontend
FROM node:20-slim AS frontend-builder

WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# Stage 2: Flask backend + Gunicorn serving API and built frontend
FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY backend/ml_models/logistic_regression_classifier.pkl ./ml_models/logistic_regression_classifier.pkl
COPY --from=frontend-builder /frontend/dist ./static_dist

EXPOSE 7860

CMD ["gunicorn", "--bind", "0.0.0.0:7860", "--workers", "1", "--threads", "4", "--timeout", "120", "app:app"]
