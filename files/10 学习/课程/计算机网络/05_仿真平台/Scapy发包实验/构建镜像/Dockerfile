FROM python:3.12-slim-bookworm

ARG SCAPY_VERSION=2.7.0

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash \
        iproute2 \
        iputils-ping \
        libpcap0.8 \
        netcat-openbsd \
        procps \
        tcpdump \
    && python -m pip install --no-cache-dir "scapy==${SCAPY_VERSION}" \
    && rm -rf /var/lib/apt/lists/*

COPY 发包.py 接收.py /lab/

WORKDIR /lab
CMD ["/bin/bash"]
