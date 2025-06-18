# Euro Coin Scraper - Deployment & Scaling Strategy

This document provides a comprehensive guide for deploying the Euro Coin Scraper application across different environments with a focus on Azure cloud infrastructure.

## Overview

The deployment strategy is designed around three stages:

1. **Stage 1**: Local development with `docker-compose`
2. **Stage 2**: CI/CD pipeline with GitHub Actions + GHCR
3. **Stage 3**: Production Kubernetes deployment on Azure

## Stage 1: Local Development

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Azure CLI (for Azure PostgreSQL setup)

### Quick Start

```bash
# Clone the repository
git clone <repository-url>
cd EuroCoinBillCollectorScraper

# Start local development environment
cd infra
docker-compose -f docker-compose.local.yml up -d

# Check services
docker-compose -f docker-compose.local.yml ps

# View logs
docker-compose -f docker-compose.local.yml logs -f euro-coin-scraper

# Access services
# - Application: http://localhost:8000
# - Flower (Celery monitoring): http://localhost:5555
# - Grafana: http://localhost:3000 (admin/admin)
# - Prometheus: http://localhost:9090
```

### Local Environment Configuration

Create a `.env` file in the `infra` directory:

```bash
# Database
DATABASE_URL=postgresql://eurocoins:eurocoins@database:5432/eurocoins

# Redis
REDIS_PASSWORD=devpassword

# Application
ENVIRONMENT=development
LOG_LEVEL=DEBUG
```

## Stage 2: CI/CD Pipeline

### GitHub Actions Setup

The CI/CD pipeline automatically:
- Runs tests and security scans
- Builds Docker images for different components
- Pushes images to GitHub Container Registry (GHCR)
- Deploys to staging/production environments

### Required GitHub Secrets

```bash
# Azure credentials
AZURE_CREDENTIALS
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID

# Container registry
GHCR_TOKEN

# Application secrets
DATABASE_PASSWORD
REDIS_PASSWORD
JWT_SECRET_KEY
ENCRYPTION_KEY
SENTRY_DSN
```

### Manual Image Build and Push

```bash
# Build application image
docker build -t ghcr.io/your-org/euro-coin-scraper/euro-coin-scraper:latest -f infra/Dockerfile .

# Build Celery image
docker build -t ghcr.io/your-org/euro-coin-scraper/euro-coin-celery:latest -f infra/Dockerfile.celery .

# Push to GHCR
echo $GHCR_TOKEN | docker login ghcr.io -u USERNAME --password-stdin
docker push ghcr.io/your-org/euro-coin-scraper/euro-coin-scraper:latest
docker push ghcr.io/your-org/euro-coin-scraper/euro-coin-celery:latest
```

## Stage 3: Kubernetes Production Deployment

### Azure Infrastructure Setup

#### 1. Create Azure PostgreSQL Flexible Server

```bash
# Create resource group
az group create --name euro-coin-scraper-rg --location westeurope

# Create PostgreSQL Flexible Server
az postgres flexible-server create \
  --resource-group euro-coin-scraper-rg \
  --name euro-coin-server \
  --location westeurope \
  --admin-user eurocoins \
  --admin-password <strong-password> \
  --sku-name Standard_D2s_v3 \
  --tier GeneralPurpose \
  --public-access 0.0.0.0 \
  --storage-size 128 \
  --version 15

# Create database
az postgres flexible-server db create \
  --resource-group euro-coin-scraper-rg \
  --server-name euro-coin-server \
  --database-name eurocoins
```

#### 2. Create Azure Key Vault

```bash
# Create Key Vault
az keyvault create \
  --name euro-coin-keyvault \
  --resource-group euro-coin-scraper-rg \
  --location westeurope

# Add secrets
az keyvault secret set --vault-name euro-coin-keyvault --name database-url --value "postgresql://eurocoins:<password>@euro-coin-server.postgres.database.azure.com:5432/eurocoins"
az keyvault secret set --vault-name euro-coin-keyvault --name redis-password --value "<redis-password>"
az keyvault secret set --vault-name euro-coin-keyvault --name jwt-secret-key --value "<jwt-secret>"
az keyvault secret set --vault-name euro-coin-keyvault --name encryption-key --value "<encryption-key>"
```

#### 3. Create AKS Cluster

```bash
# Create AKS cluster
az aks create \
  --resource-group euro-coin-scraper-rg \
  --name euro-coin-aks \
  --node-count 3 \
  --node-vm-size Standard_D4s_v3 \
  --enable-addons monitoring \
  --enable-managed-identity \
  --generate-ssh-keys \
  --network-plugin azure \
  --network-policy azure

# Get credentials
az aks get-credentials --resource-group euro-coin-scraper-rg --name euro-coin-aks
```

### Kubernetes Deployment

#### 1. Install Required Components

```bash
# Install ingress-nginx
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.8.1/deploy/static/provider/cloud/deploy.yaml

# Install cert-manager
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.12.0/cert-manager.yaml

# Install Azure Key Vault CSI driver
helm repo add csi-secrets-store-provider-azure https://azure.github.io/secrets-store-csi-driver-provider-azure/charts
helm install csi csi-secrets-store-provider-azure/csi-secrets-store-provider-azure

# Install KEDA for autoscaling
kubectl apply -f https://github.com/kedacore/keda/releases/download/v2.11.0/keda-2.11.0.yaml

# Install Prometheus Operator (optional)
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install prometheus prometheus-community/kube-prometheus-stack
```

#### 2. Deploy Application

```bash
# Navigate to Kubernetes manifests
cd infra/k8s

# Deploy to production
kubectl apply -k overlays/production

# Check deployment status
kubectl get pods -n euro-coin-scraper
kubectl get services -n euro-coin-scraper
kubectl get ingress -n euro-coin-scraper

# Check HPA status
kubectl get hpa -n euro-coin-scraper
```

### Configuration Management

#### Update Azure Key Vault References

Edit `infra/k8s/base/azure-keyvault.yaml` and update:
- `userAssignedIdentityID`
- `keyvaultName`
- `tenantId`

#### Update Domain Configuration

Edit `infra/k8s/base/ingress.yaml` and update:
- Domain names in certificates
- Email addresses for Let's Encrypt
- Azure DNS configuration

### Monitoring and Observability

#### Access Monitoring Services

```bash
# Port forward to Grafana
kubectl port-forward -n euro-coin-scraper svc/grafana-service 3000:3000

# Port forward to Prometheus
kubectl port-forward -n euro-coin-scraper svc/prometheus-service 9090:9090

# Port forward to Flower
kubectl port-forward -n euro-coin-scraper svc/flower-service 5555:5555
```

#### Key Metrics to Monitor

1. **Application Metrics**:
   - Request latency (p95, p99)
   - Error rate
   - Throughput (requests/second)

2. **Celery Metrics**:
   - Queue length
   - Task processing rate
   - Task failure rate
   - Worker utilization

3. **Infrastructure Metrics**:
   - CPU and memory usage
   - Disk I/O
   - Network throughput
   - Pod restart count

### Scaling Configuration

#### Horizontal Pod Autoscaler (HPA)

The application includes advanced HPA configurations:

1. **Main Application**: Scales 2-10 pods based on CPU/memory
2. **Celery Workers**: Scales 2-50 pods based on queue length and metrics
3. **KEDA Integration**: Advanced autoscaling based on Redis queue metrics

#### Manual Scaling

```bash
# Scale application
kubectl scale deployment euro-coin-scraper-app --replicas=5 -n euro-coin-scraper

# Scale Celery workers
kubectl scale deployment celery-worker --replicas=10 -n euro-coin-scraper
```

### Security Considerations

1. **Pod Security Standards**: All pods run with restricted security contexts
2. **Network Policies**: Traffic is restricted between components
3. **Secret Management**: Azure Key Vault integration for sensitive data
4. **TLS**: End-to-end encryption with cert-manager
5. **RBAC**: Least-privilege access controls

### Backup and Disaster Recovery

#### Database Backup

```bash
# Create automated backup policy for PostgreSQL
az postgres flexible-server backup create \
  --resource-group euro-coin-scraper-rg \
  --server-name euro-coin-server \
  --backup-name daily-backup
```

#### Application State

- Redis data is persistent with PVCs
- Application logs are shipped to Azure Monitor
- Configuration is stored in Git (GitOps)

### Troubleshooting

#### Common Issues

1. **Pods not starting**:
   ```bash
   kubectl describe pod <pod-name> -n euro-coin-scraper
   kubectl logs <pod-name> -n euro-coin-scraper
   ```

2. **Database connection issues**:
   ```bash
   kubectl exec -it <app-pod> -n euro-coin-scraper -- psql $DATABASE_URL
   ```

3. **Certificate issues**:
   ```bash
   kubectl describe certificate -n euro-coin-scraper
   kubectl logs -n cert-manager deployment/cert-manager
   ```

4. **Autoscaling not working**:
   ```bash
   kubectl describe hpa -n euro-coin-scraper
   kubectl top pods -n euro-coin-scraper
   ```

### Performance Optimization

1. **Database Optimization**:
   - Connection pooling with PgBouncer
   - Read replicas for heavy queries
   - Proper indexing strategy

2. **Caching Strategy**:
   - Redis for session and application cache
   - CDN for static assets
   - HTTP caching headers

3. **Resource Optimization**:
   - Vertical Pod Autoscaler (VPA) for right-sizing
   - Node autoscaling for cost optimization
   - Spot instances for non-critical workloads

### Cost Optimization

1. **Resource Management**:
   - Use resource requests and limits
   - Implement pod disruption budgets
   - Use Azure Spot VMs for development

2. **Auto-shutdown**:
   - Scale down development environments after hours
   - Use Azure Dev/Test pricing

3. **Monitoring Costs**:
   - Azure Cost Management alerts
   - Resource tagging for cost allocation

## Maintenance

### Regular Tasks

1. **Security Updates**:
   - Update base images monthly
   - Scan for vulnerabilities with Trivy
   - Update Kubernetes components

2. **Performance Review**:
   - Review metrics and dashboards weekly
   - Optimize resource allocation
   - Database performance tuning

3. **Backup Verification**:
   - Test backup restoration monthly
   - Verify disaster recovery procedures

### Deployment Checklist

- [ ] Update Azure Key Vault secrets
- [ ] Update domain configuration
- [ ] Review resource limits
- [ ] Test database connectivity
- [ ] Verify monitoring setup
- [ ] Check security scanning results
- [ ] Validate backup procedures
- [ ] Test autoscaling configuration
- [ ] Review cost projections

For additional support, refer to the application documentation or contact the development team.

