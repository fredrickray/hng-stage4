FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN addgroup -S appgroup && adduser -S appuser -G appgroup

COPY app/main.py /app/main.py

USER appuser

EXPOSE 3000

CMD ["python", "/app/main.py"]
