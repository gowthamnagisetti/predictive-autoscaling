FROM python:3.12-slim AS base
WORKDIR /app
COPY server.py model.py load.py compare.py ./
ENTRYPOINT ["python","-u","server.py"]

FROM base AS transformer
RUN pip install --no-cache-dir torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu && python model.py
ENV MODEL=transformer

FROM base AS demo
USER 10001
