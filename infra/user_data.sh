#!/bin/bash
set -euxo pipefail

exec > /var/log/visionmesh-bootstrap.log 2>&1

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends ca-certificates curl gnupg

# Install Docker Engine + Compose v2
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list

apt-get update -y
apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-compose-plugin
systemctl enable --now docker

mkdir -p /opt/visionmesh
cd /opt/visionmesh

# Same-origin Nginx config: serves UI + proxies /api and /health to gateway (zero CORS issues)
cat > /opt/visionmesh/nginx.conf <<'EOF'
server {
    listen 80;
    server_name _;
    client_max_body_size 60M;

    location /api/ {
        proxy_pass http://gateway:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;
    }

    location /health/ {
        proxy_pass http://gateway:8000/health/;
        proxy_set_header Host $host;
    }

    location /docs {
        proxy_pass http://gateway:8000/docs;
        proxy_set_header Host $host;
    }

    location /openapi.json {
        proxy_pass http://gateway:8000/openapi.json;
        proxy_set_header Host $host;
    }

    location / {
        proxy_pass http://frontend:3000/;
        proxy_set_header Host $host;
    }
}
EOF

# Pull all 7 public Docker Hub images and run with a single-origin reverse proxy on ports 80 & 3000
cat > /opt/visionmesh/docker-compose.yml <<'EOF'
networks:
  visionmesh-internal:
    driver: bridge
    internal: true

volumes:
  visionmesh-artifacts:
  visionmesh-jobs:

x-worker-defaults: &worker-defaults
  restart: unless-stopped
  environment:
    - ARTIFACT_DIR=/data/artifacts
  volumes:
    - visionmesh-artifacts:/data/artifacts
  networks:
    - visionmesh-internal
  healthcheck:
    test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"]
    interval: 15s
    timeout: 5s
    retries: 3
    start_period: 25s

services:
  proxy:
    image: nginx:alpine
    restart: unless-stopped
    ports:
      - "0.0.0.0:80:80"
      - "0.0.0.0:3000:80"
    volumes:
      - /opt/visionmesh/nginx.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - frontend
      - gateway
    networks:
      - default

  frontend:
    image: voidvisual/visionmesh-frontend:v1.2.0
    restart: unless-stopped
    command: ["sh", "-c", "sed -i 's|http://127.0.0.1:8000||g' /app/app.js && sed -i 's|http://127.0.0.1:8000|Same-origin /api|g' /app/index.html && python -m http.server 3000 --bind 0.0.0.0"]
    networks:
      - default

  gateway:
    image: voidvisual/visionmesh-gateway:v1.2.0
    restart: unless-stopped
    environment:
      - MAX_IMAGE_BYTES=10485760
      - MAX_IMAGE_PIXELS=40000000
      - MAX_VIDEO_BYTES=52428800
      - MAX_INFLIGHT_REQUESTS=4
      - IMAGE_DEADLINE_SECONDS=30
      - ARTIFACT_TTL_SECONDS=3600
      - ARTIFACT_DIR=/data/artifacts
      - JOBS_DB_PATH=/data/jobs/jobs.sqlite3
    ports:
      - "0.0.0.0:8000:8000"
    volumes:
      - visionmesh-artifacts:/data/artifacts
      - visionmesh-jobs:/data/jobs
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 15s
    networks:
      - default
      - visionmesh-internal

  detect:
    <<: *worker-defaults
    image: voidvisual/visionmesh-detect:v1.2.0

  segmentation:
    <<: *worker-defaults
    image: voidvisual/visionmesh-segmentation:v1.2.0

  pose:
    <<: *worker-defaults
    image: voidvisual/visionmesh-pose:v1.2.0

  classification:
    <<: *worker-defaults
    image: voidvisual/visionmesh-classification:v1.2.0

  obb:
    <<: *worker-defaults
    image: voidvisual/visionmesh-obb:v1.2.0
EOF

docker compose pull
docker compose up -d
echo "=== VISIONMESH BOOTSTRAP COMPLETE ==="
