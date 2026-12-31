# Self-contained VisionMesh AI model worker image with baked YOLO26s weight.
# License: AGPL-3.0 (Ultralytics YOLO26s) — Source: https://github.com/voidVisual/VisionMesh-AI
FROM ultralytics/ultralytics:latest-cpu

ARG SERVICE_NAME
ARG WEIGHT_FILE

WORKDIR /app

COPY services/${SERVICE_NAME}/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY packages/schemas /app/packages/schemas
RUN pip install --no-cache-dir /app/packages/schemas

COPY models/${WEIGHT_FILE} /models/${WEIGHT_FILE}
ENV MODEL_WEIGHT_PATH=/models/${WEIGHT_FILE}

COPY services/${SERVICE_NAME}/app /app/app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
