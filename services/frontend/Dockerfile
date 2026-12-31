# VisionMesh AI — Frontend UI image (AGPL-3.0 / https://github.com/voidVisual/VisionMesh-AI)
FROM python:3.11-slim

WORKDIR /app
COPY services/frontend /app

EXPOSE 3000
CMD ["python", "-m", "http.server", "3000", "--bind", "0.0.0.0"]
