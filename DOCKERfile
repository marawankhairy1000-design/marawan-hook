FROM python:3.11-slim
RUN apt-get update && apt-get install -y curl git && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y nodejs && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY server.py .
RUN git clone https://github.com/backuphost/Deobf-Luraph-v15.1 /app/vendor/luraph-v15 && \
    git clone https://github.com/prostone55/Ironveil-Deobfuscator-V1 /app/vendor/ironveil-v1 && \
    git clone https://github.com/Melodieshusband/MoonSec-Deobfuscator /app/vendor/moonsec-deobf && \
    git clone https://github.com/Raikou-glitch/unprom /app/vendor/unprom && \
    git clone https://github.com/Melodieshusband/IronBrew-Deobfuscator /app/vendor/ironbrew-deobf
RUN cd /app/vendor/ironveil-v1/deobfuscator && npm install || true
EXPOSE 8080
CMD ["python", "server.py"]
