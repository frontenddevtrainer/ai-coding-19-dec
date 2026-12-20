FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.8.23 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY talentmatch ./talentmatch
RUN uv sync --locked --no-dev

FROM python:3.13-slim
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8000
# Worker aur migration job isi image ko alag command ke saath chalate hain.
CMD ["uvicorn", "talentmatch.api.app:build_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
