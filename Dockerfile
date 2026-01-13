# syntax=docker/dockerfile:1

# Comments are provided throughout this file to help you get started.
# If you need more help, visit the Dockerfile reference guide at
# https://docs.docker.com/go/dockerfile-reference/

# Want to help us make this template better? Share your feedback here: https://forms.gle/ybq9Krt8jtBL3iCk7

ARG PYTHON_VERSION=3.12.10
FROM python:${PYTHON_VERSION}-slim as base

# Prevents Python from writing pyc files.
ENV PYTHONDONTWRITEBYTECODE=1

# Keeps Python from buffering stdout and stderr to avoid situations where
# the application crashes without emitting any logs due to buffering.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Create a non-privileged user that the app will run under.
# See https://docs.docker.com/go/dockerfile-user-best-practices/
ARG UID=10001
RUN adduser \
    --disabled-password \
    --gecos "" \
    --home "/nonexistent" \
    --shell "/sbin/nologin" \
    --no-create-home \
    --uid "${UID}" \
    appuser

# Copy dependency definitions and install them. Keeping this step before
# copying the rest of the source ensures Docker layer caching works even when
# the application code changes.
COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --no-cache-dir -r requirements.txt

# Switch to the non-privileged user to run the application.
USER appuser

# Copy the source code into the container.
COPY . .

# Expose the port that the application listens on.
EXPOSE 5000

# Run the application using gunicorn. Using python -m ensures the correct
# interpreter path even when the executable is not on PATH.
#CMD ["python", "-m", "gunicorn", "web:app", "--bind=0.0.0.0:5000"]
#Note: Using "*" trusts all proxies. If you want tighter security, replace "*" with specific proxy IPs or networks (e.g., --forwarded-allow-ips "10.0.0.0/8,172.16.0.0/12").
CMD ["python", "-m", "gunicorn", "web:app", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "--error-logfile", "-", "--forwarded-allow-ips", "*"]