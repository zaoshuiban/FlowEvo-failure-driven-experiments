FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive TZ=UTC LANG=C.UTF-8 LC_ALL=C.UTF-8 HOME=/tmp/home
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-calc time && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir openpyxl==3.1.5 pandas==2.2.3 numpy==2.2.6 tqdm==4.67.1
WORKDIR /workspace
USER 65534:65534
