FROM ultralytics/ultralytics:latest-cpu

WORKDIR /app

COPY services/classification/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY packages/schemas /app/packages/schemas
RUN pip install --no-cache-dir /app/packages/schemas

COPY services/classification/app /app/app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
