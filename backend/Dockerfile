# API image: install the runtime requirements first so the layer is cached,
# then copy the application. Test tools live in requirements-dev.txt, which is
# not copied in.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as a non-root user.
RUN useradd --system --no-create-home appuser
USER appuser

EXPOSE 8000

# The store is in memory, so more than one worker would give each worker its
# own separate data; exactly one worker, via the app factory.
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]