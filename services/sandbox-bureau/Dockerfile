FROM python:3.11-slim
WORKDIR /app
COPY shared/contracts /opt/shared/contracts
RUN pip install --no-cache-dir -e /opt/shared/contracts
COPY services/sandbox-bureau/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY services/sandbox-bureau/app /app/app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
