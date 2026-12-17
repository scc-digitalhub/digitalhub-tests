FROM python:3.12

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_SYSTEM_PYTHON=1

RUN uv pip install "digitalhub-installer[all]>=0.16.2b0, <0.17" fastparquet

RUN useradd -r -m -u 8877 nonroot
USER 8877

WORKDIR /app
COPY --chown=8877:8877 . /app

ENTRYPOINT ["/app/execute.sh"]
