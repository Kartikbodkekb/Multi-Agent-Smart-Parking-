# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

# Use the OpenEnv base image for optimized environment management
ARG BASE_IMAGE=ghcr.io/meta-pytorch/openenv-base:latest
FROM ${BASE_IMAGE} AS builder

WORKDIR /app

# 1. Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends git curl && \
    rm -rf /var/lib/apt/lists/*

# 2. Ensure uv is available for fast dependency resolution
RUN if ! command -v uv >/dev/null 2>&1; then \
        curl -LsSf https://astral.sh/uv/install.sh | sh && \
        mv /root/.local/bin/uv /usr/local/bin/uv; \
    fi

# 3. Copy project files
COPY . /app/env
WORKDIR /app/env

# 4. Install dependencies directly into the system environment
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system -r requirements.txt

# ============================================
# CRITICAL FIX FOR HACKATHON
# ============================================
# Set PYTHONPATH so Python can find modules in /app/env
ENV PYTHONPATH=/app/env


# Final runtime stage
FROM ${BASE_IMAGE}

WORKDIR /app

# Copy the project code from builder
COPY --from=builder /app/env /app/env

# Set environment variables
ENV PYTHONPATH="/app/env"
ENV PYTHONUNBUFFERED=1

# ============================================
# HACKATHON ENTRY POINT
# ============================================
# The judges will look for inference.py as the entry point
# Make sure inference.py exists in your project root!
#
# This CMD will run: python /app/env/inference.py
# OR if you prefer relative path with WORKDIR:
# WORKDIR /app/env
# CMD ["python", "inference.py"]

WORKDIR /app/env
CMD ["python", "inference.py"]

# ============================================
# OPTIONAL: If you need the web server for development
# Uncomment the lines below, but the judges will NOT use this
# ============================================
# EXPOSE 8000
# HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
#     CMD curl -f http://localhost:8000/health || exit 1
# CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
