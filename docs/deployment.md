# 🚀 部署指南

本指南详细介绍私人大脑系统的各种部署方式，从开发环境到生产集群。

## 📋 部署选项对比

| 部署方式 | 复杂度 | 性能 | 可扩展性 | 适用场景 |
|----------|--------|------|----------|----------|
| Docker Compose | ⭐⭐ | ⭐⭐⭐ | ⭐⭐ | 个人/小团队 |
| 手动部署 | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ | 开发测试 |
| Kubernetes | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 企业级 |
| 云端部署 | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | SaaS服务 |

## 🐳 Docker Compose 部署（推荐）

### 1. 准备环境

```bash
# 安装 Docker 和 Docker Compose
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# 安装 Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 2. 克隆和配置

```bash
# 克隆项目
git clone https://github.com/your-org/brain-system.git
cd brain-system

# 配置环境变量
cp backend/config.env.example backend/.env

# 编辑配置文件
nano backend/.env
```

### 3. 基础配置

```env
# backend/.env
APP_NAME="私人大脑系统"
DEBUG=false
HOST="0.0.0.0"
PORT=8000

# Elasticsearch配置
ELASTICSEARCH_URL="http://elasticsearch:9200"

# 选择LLM提供者
DEFAULT_LLM_PROVIDER="ollama"
OLLAMA_URL="http://ollama:11434"
OLLAMA_MODEL="qwen2.5:7b"

# 如果使用云端LLM，填入API密钥
# OPENAI_API_KEY="your-openai-key"
# ANTHROPIC_API_KEY="your-anthropic-key"
```

### 4. 启动服务

```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f brain-backend
```

### 5. 初始化数据

```bash
# 下载Ollama模型
docker-compose exec ollama ollama pull qwen2.5:7b
docker-compose exec ollama ollama pull nomic-embed-text

# 验证服务
curl http://localhost:8000/health
curl http://localhost:9200/_cluster/health
```

## 🔧 手动部署

### 1. 系统要求

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3.9 python3.9-venv python3.9-dev
sudo apt install nodejs npm
sudo apt install git curl wget

# CentOS/RHEL
sudo yum update
sudo yum install python39 python39-devel
sudo yum install nodejs npm
sudo yum install git curl wget
```

### 2. Elasticsearch 安装

```bash
# 下载并安装Elasticsearch
wget https://artifacts.elastic.co/downloads/elasticsearch/elasticsearch-8.11.0-linux-x86_64.tar.gz
tar -xzf elasticsearch-8.11.0-linux-x86_64.tar.gz
cd elasticsearch-8.11.0

# 配置
echo 'discovery.type: single-node' >> config/elasticsearch.yml
echo 'xpack.security.enabled: false' >> config/elasticsearch.yml

# 启动
./bin/elasticsearch -d
```

### 3. Redis 安装（可选）

```bash
# Ubuntu/Debian
sudo apt install redis-server

# CentOS/RHEL  
sudo yum install redis

# 启动服务
sudo systemctl start redis
sudo systemctl enable redis
```

### 4. Ollama 安装

```bash
# 安装Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# 启动服务
systemctl start ollama
systemctl enable ollama

# 下载模型
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

### 5. 后端部署

```bash
cd backend

# 创建虚拟环境
python3.9 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp config.env.example .env
nano .env

# 启动服务（开发模式）
uvicorn main:app --host 0.0.0.0 --port 8000

# 生产模式
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

### 6. 系统服务配置

```bash
# 创建systemd服务文件
sudo nano /etc/systemd/system/brain-backend.service
```

```ini
[Unit]
Description=Brain System Backend
After=network.target elasticsearch.service

[Service]
Type=exec
User=brain
Group=brain
WorkingDirectory=/opt/brain-system/backend
Environment=PATH=/opt/brain-system/backend/venv/bin
ExecStart=/opt/brain-system/backend/venv/bin/gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# 启用服务
sudo systemctl daemon-reload
sudo systemctl enable brain-backend
sudo systemctl start brain-backend
```

## ☸️ Kubernetes 部署

### 1. 准备集群

```bash
# 安装kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl

# 验证集群连接
kubectl cluster-info
```

### 2. 创建命名空间

```yaml
# k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: brain-system
  labels:
    name: brain-system
```

### 3. ConfigMap 配置

```yaml
# k8s/configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: brain-config
  namespace: brain-system
data:
  APP_NAME: "私人大脑系统"
  DEBUG: "false"
  HOST: "0.0.0.0"
  PORT: "8000"
  ELASTICSEARCH_URL: "http://elasticsearch-service:9200"
  REDIS_URL: "redis://redis-service:6379/0"
  DEFAULT_LLM_PROVIDER: "ollama"
  OLLAMA_URL: "http://ollama-service:11434"
```

### 4. Secrets 配置

```yaml
# k8s/secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: brain-secrets
  namespace: brain-system
type: Opaque
stringData:
  OPENAI_API_KEY: "your-openai-key"
  ANTHROPIC_API_KEY: "your-anthropic-key"
  SECRET_KEY: "your-secret-key"
```

### 5. Elasticsearch 部署

```yaml
# k8s/elasticsearch.yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: elasticsearch
  namespace: brain-system
spec:
  serviceName: elasticsearch-service
  replicas: 1
  selector:
    matchLabels:
      app: elasticsearch
  template:
    metadata:
      labels:
        app: elasticsearch
    spec:
      containers:
      - name: elasticsearch
        image: docker.elastic.co/elasticsearch/elasticsearch:8.11.0
        env:
        - name: discovery.type
          value: single-node
        - name: xpack.security.enabled
          value: "false"
        - name: ES_JAVA_OPTS
          value: "-Xms1g -Xmx2g"
        ports:
        - containerPort: 9200
        - containerPort: 9300
        volumeMounts:
        - name: es-data
          mountPath: /usr/share/elasticsearch/data
        resources:
          requests:
            memory: "2Gi"
            cpu: "500m"
          limits:
            memory: "4Gi"
            cpu: "2"
  volumeClaimTemplates:
  - metadata:
      name: es-data
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 20Gi
---
apiVersion: v1
kind: Service
metadata:
  name: elasticsearch-service
  namespace: brain-system
spec:
  selector:
    app: elasticsearch
  ports:
  - name: http
    port: 9200
    targetPort: 9200
  - name: transport
    port: 9300
    targetPort: 9300
```

### 6. 后端服务部署

```yaml
# k8s/backend.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: brain-backend
  namespace: brain-system
spec:
  replicas: 3
  selector:
    matchLabels:
      app: brain-backend
  template:
    metadata:
      labels:
        app: brain-backend
    spec:
      containers:
      - name: brain-backend
        image: brain-system/backend:latest
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: brain-config
        - secretRef:
            name: brain-secrets
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: brain-backend-service
  namespace: brain-system
spec:
  selector:
    app: brain-backend
  ports:
  - port: 8000
    targetPort: 8000
  type: ClusterIP
```

### 7. Ingress 配置

```yaml
# k8s/ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: brain-ingress
  namespace: brain-system
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  tls:
  - hosts:
    - brain.yourdomain.com
    secretName: brain-tls
  rules:
  - host: brain.yourdomain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: brain-backend-service
            port:
              number: 8000
```

### 8. 部署应用

```bash
# 应用所有配置
kubectl apply -f k8s/

# 查看部署状态
kubectl get pods -n brain-system
kubectl get services -n brain-system

# 查看日志
kubectl logs -f deployment/brain-backend -n brain-system
```

## ☁️ 云端部署

### 1. AWS 部署

```yaml
# aws/docker-compose.yml
version: '3.8'
services:
  brain-backend:
    image: your-ecr-repo/brain-backend:latest
    environment:
      - ELASTICSEARCH_URL=https://your-es-domain.region.es.amazonaws.com
      - REDIS_URL=redis://your-elasticache-endpoint:6379
      - DEFAULT_LLM_PROVIDER=openai
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    ports:
      - "8000:8000"
```

```bash
# 部署到EC2
aws ec2 run-instances \
  --image-id ami-0abcdef1234567890 \
  --count 1 \
  --instance-type t3.large \
  --key-name your-key-pair \
  --security-group-ids sg-903004f8 \
  --subnet-id subnet-6e7f829e \
  --user-data file://user-data.sh
```

### 2. GCP 部署

```yaml
# gcp/app.yaml
runtime: python39
service: brain-system

env_variables:
  ELASTICSEARCH_URL: "https://your-es-instance"
  REDIS_URL: "redis://your-memorystore-ip:6379"
  DEFAULT_LLM_PROVIDER: "openai"
  OPENAI_API_KEY: "your-key"

automatic_scaling:
  min_instances: 1
  max_instances: 10
  target_cpu_utilization: 0.6

resources:
  cpu: 2
  memory_gb: 4
```

```bash
# 部署到App Engine
gcloud app deploy gcp/app.yaml
```

### 3. Azure 部署

```yaml
# azure/docker-compose.yml
version: '3.8'
services:
  brain-backend:
    image: yourregistry.azurecr.io/brain-backend:latest
    environment:
      - ELASTICSEARCH_URL=https://your-search-service.search.windows.net
      - REDIS_URL=redis://your-redis-cache.redis.cache.windows.net:6380
      - DEFAULT_LLM_PROVIDER=openai
      - OPENAI_API_KEY=${OPENAI_API_KEY}
```

## 🔧 高级配置

### 1. 负载均衡

```nginx
# nginx.conf
upstream brain_backend {
    server backend1:8000 weight=3;
    server backend2:8000 weight=2;
    server backend3:8000 weight=1;
}

server {
    listen 80;
    server_name brain.yourdomain.com;
    
    location / {
        proxy_pass http://brain_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket支持
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### 2. SSL/TLS 配置

```bash
# 使用Certbot获取SSL证书
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d brain.yourdomain.com

# 自动续期
sudo crontab -e
# 添加: 0 12 * * * /usr/bin/certbot renew --quiet
```

### 3. 监控配置

```yaml
# docker-compose.monitoring.yml
version: '3.8'
services:
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
  
  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana-data:/var/lib/grafana

volumes:
  grafana-data:
```

### 4. 备份策略

```bash
#!/bin/bash
# backup.sh

# Elasticsearch备份
curl -X PUT "localhost:9200/_snapshot/brain_backup" -H 'Content-Type: application/json' -d'
{
  "type": "fs",
  "settings": {
    "location": "/backup/elasticsearch"
  }
}'

# 创建快照
curl -X PUT "localhost:9200/_snapshot/brain_backup/snapshot_$(date +%Y%m%d_%H%M%S)" -H 'Content-Type: application/json' -d'
{
  "indices": "brain_*",
  "ignore_unavailable": true,
  "include_global_state": false
}'

# 配置文件备份
tar -czf /backup/config_$(date +%Y%m%d).tar.gz backend/.env docker-compose.yml

# 上传到云存储
aws s3 cp /backup/ s3://your-backup-bucket/ --recursive
```

## 🔍 故障排除

### 1. 常见问题

```bash
# 检查服务状态
docker-compose ps
kubectl get pods -n brain-system

# 查看详细日志
docker-compose logs -f brain-backend
kubectl logs -f deployment/brain-backend -n brain-system

# 检查网络连接
curl -v http://localhost:8000/health
kubectl exec -it pod-name -- curl http://elasticsearch-service:9200

# 资源使用情况
docker stats
kubectl top pods -n brain-system
```

### 2. 性能调优

```yaml
# 生产环境优化配置
version: '3.8'
services:
  brain-backend:
    deploy:
      resources:
        limits:
          cpus: '4.0'
          memory: 8G
        reservations:
          cpus: '2.0'
          memory: 4G
    environment:
      - WORKERS=8
      - MAX_REQUESTS=1000
      - MAX_REQUESTS_JITTER=100
      - TIMEOUT=60
      - KEEPALIVE=2
      
  elasticsearch:
    environment:
      - ES_JAVA_OPTS=-Xms4g -Xmx4g
      - bootstrap.memory_lock=true
    ulimits:
      memlock:
        soft: -1
        hard: -1
      nofile:
        soft: 65536
        hard: 65536
```

### 3. 安全加固

```bash
# 防火墙配置
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw deny 9200/tcp  # 只允许内部访问ES
sudo ufw enable

# 限制访问
echo 'network.host: 127.0.0.1' >> /etc/elasticsearch/elasticsearch.yml

# 启用认证
echo 'xpack.security.enabled: true' >> /etc/elasticsearch/elasticsearch.yml
```

通过以上部署指南，您可以根据实际需求选择合适的部署方式，从个人开发到企业级生产环境都能得到有效支持。