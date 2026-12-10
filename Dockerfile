FROM apify/actor-python:3.12

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /usr/src/app

COPY pyproject.toml ./
RUN uv pip install --system --no-cache .

COPY .actor ./.actor
COPY src ./src

USER myuser

CMD ["python3", "-m", "src"]
