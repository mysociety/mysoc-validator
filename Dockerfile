FROM python:3.11-trixie

ENV DEBIAN_FRONTEND noninteractive
ENV POETRY_VERSION 2.2.1
COPY pyproject.toml poetry.loc[k] README.md /
RUN curl -sSL https://install.python-poetry.org | python - && \
    echo 'export PATH="/root/.local/bin:$PATH"' > ~/.bashrc && \
    export PATH="/root/.local/bin:$PATH"  && \
    poetry config virtualenvs.create false && \
    poetry self add poetry-bumpversion && \
    poetry install --no-root && \
    echo "/workspaces/mysoc-validator/src/" > /usr/local/lib/python3.11/site-packages/mysoc_validator.pth