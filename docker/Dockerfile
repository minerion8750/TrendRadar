FROM python:3.11-slim

ENV LANG=C.UTF-8 \
    TZ=Australia/Melbourne

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir uv \
    && uv pip install --system --no-cache .[dev]

COPY configs ./configs
COPY Makefile ./Makefile

ENTRYPOINT ["hotstore"]
CMD ["--help"]
