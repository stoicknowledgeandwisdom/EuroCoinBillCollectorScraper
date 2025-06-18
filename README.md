# 🪙 Euro Coin Bill Collector Platform

**Comprehensive scraping, CRM, and messaging system for European numismatic collectors**

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18+-blue.svg)](https://react.dev)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GDPR](https://img.shields.io/badge/GDPR-Compliant-green.svg)](docs/gdpr/README.md)

## 🌟 Overview

The Euro Coin Bill Collector Platform is an enterprise-grade solution designed for numismatic dealers, auction houses, and collectors to automate contact discovery, relationship management, and multi-channel marketing across European collector communities.

### 🎯 Key Features

**🕷️ Multi-Platform Scraping Engine**
- eBay auctions & seller profiles (all European markets)
- Catawiki auction data & collector insights
- Specialized numismatic forums (phpBB, vBulletin, Discourse)
- Instagram collector discovery via hashtags
- Anti-detection with proxy rotation & CAPTCHA solving

**💼 Advanced CRM System**
- AI-powered lead scoring & collector identification
- Dynamic contact segmentation & behavioral analysis
- Engagement tracking across all touchpoints
- Pipeline management with conversion optimization

**📱 Multi-Channel Messaging**
- Email campaigns with DKIM authentication
- WhatsApp Business API integration
- Telegram bot with rich media support
- Social media outreach (Instagram, Facebook, X/Twitter)
- eBay direct messaging integration

**🤖 Campaign Automation**
- Visual workflow builder with behavioral triggers
- A/B testing with statistical significance
- Real-time analytics & performance tracking
- Personalized content generation

**🛡️ Enterprise Security & GDPR**
- End-to-end encryption (AES-256)
- Granular consent management
- Complete audit logging
- Automated data retention policies
- Right to erasure compliance

## 🚀 Quick Start

### 1. System Requirements

- **Python**: 3.11+ 
- **Node.js**: 18+
- **PostgreSQL**: 14+
- **Redis**: 7+
- **Docker**: 20+ (optional)

### 2. Installation

```bash
# Clone the repository
git clone https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper.git
cd EuroCoinBillCollectorScraper

# Install Python dependencies
pip install -r requirements.txt

# Install frontend dependencies
cd src/ui && npm install && cd ../..

# Install Playwright browsers
playwright install chromium
```

### 3. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit configuration (required)
vim .env
```

**Essential Environment Variables:**
```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/eurocoincollector

# Redis
REDIS_URL=redis://localhost:6379/0

# Security
SECRET_KEY=your-super-secret-key-here
ENCRYPTION_KEY=your-32-byte-encryption-key

# Messaging APIs (optional)
SMTP_HOST=your-smtp-server.com
WHATSAPP_TOKEN=your-whatsapp-token
TELEGRAM_BOT_TOKEN=your-telegram-token
```

### 4. Launch System

**Option A: Quick Start (Recommended)**
```bash
# Start all services with monitoring
python run_system.py start

# Access the application:
# 🌐 API Documentation: http://localhost:8000/docs
# 🎨 Frontend Dashboard: http://localhost:3000
# ✅ Health Check: http://localhost:8000/health
```

**Option B: Docker Compose**
```bash
# Start with Docker
docker-compose up -d

# View logs
docker-compose logs -f
```

**Option C: Manual Services**
```bash
# Terminal 1: API Server
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Celery Worker
celery -A src.workers.tasks.celery_app worker --loglevel=info

# Terminal 3: Frontend
cd src/ui && npm run dev
```

### 5. First Steps

1. **Access Dashboard**: Navigate to `http://localhost:3000`
2. **Login**: Use default credentials (admin/admin) - **Change immediately!**
3. **Configure Scrapers**: Go to Settings → Scrapers → Add your target sites
4. **Run Test Scrape**: Start with a small test (5-10 pages) to verify setup
5. **Review GDPR Settings**: Ensure compliance with your local regulations

## 📊 System Architecture

```mermaid
graph TB
    UI[React Frontend] --> API[FastAPI Backend]
    API --> DB[(PostgreSQL)]
    API --> REDIS[(Redis Cache)]
    API --> CELERY[Celery Workers]
    
    CELERY --> SCRAPERS[Spider Engine]
    CELERY --> MESSAGING[Message Gateways]
    CELERY --> CAMPAIGNS[Campaign Engine]
    
    SCRAPERS --> EBAY[eBay API]
    SCRAPERS --> CATAWIKI[Catawiki]
    SCRAPERS --> FORUMS[Forums]
    SCRAPERS --> INSTAGRAM[Instagram]
    
    MESSAGING --> EMAIL[SMTP/DKIM]
    MESSAGING --> WA[WhatsApp API]
    MESSAGING --> TG[Telegram Bot]
    MESSAGING --> SOCIAL[Social Media APIs]
```

## 🎯 Use Cases

### For Numismatic Dealers
- **Lead Generation**: Automatically discover new collectors across platforms
- **Market Intelligence**: Track pricing trends and collector behavior
- **Customer Outreach**: Personalized campaigns based on collecting interests
- **Inventory Matching**: Connect specific coins/bills with interested collectors

### For Auction Houses
- **Bidder Acquisition**: Identify and engage potential bidders
- **Lot Promotion**: Targeted marketing for high-value items
- **Market Analysis**: Understand collector demand patterns
- **Post-Sale Follow-up**: Build long-term relationships

### For Collectors
- **Network Building**: Connect with like-minded collectors
- **Market Monitoring**: Track items of interest across platforms
- **Deal Alerts**: Automated notifications for relevant auctions
- **Community Engagement**: Participate in forum discussions

## 📚 Documentation

| Topic | Description | Link |
|-------|-------------|------|
| 🚀 **Getting Started** | Complete setup guide | [docs/getting-started.md](docs/getting-started.md) |
| 🔧 **API Reference** | Complete API documentation | [docs/api/README.md](docs/api/README.md) |
| 🕷️ **Scraping Guide** | Spider configuration & best practices | [docs/scrapers/README.md](docs/scrapers/README.md) |
| 💼 **CRM Features** | Contact management & lead scoring | [docs/crm/README.md](docs/crm/README.md) |
| 📱 **Messaging Setup** | Multi-channel configuration | [docs/messaging/README.md](docs/messaging/README.md) |
| 🤖 **Campaign Automation** | Workflow builder & triggers | [docs/automation/README.md](docs/automation/README.md) |
| 🛡️ **GDPR Compliance** | Data protection & privacy | [docs/gdpr/README.md](docs/gdpr/README.md) |
| 🚢 **Deployment** | Production deployment guide | [docs/deployment/README.md](docs/deployment/README.md) |
| 🔧 **Development** | Contributing & development setup | [docs/development/README.md](docs/development/README.md) |

## 🛠️ Management Commands

```bash
# System Management
python run_system.py start              # Start all services
python run_system.py stop               # Stop all services
python run_system.py restart            # Restart all services
python run_system.py status             # Check service status
python run_system.py validate           # Run validation tests

# Service-Specific
python run_system.py start --services api celery_worker
python run_system.py restart --services frontend

# Development Mode
python run_system.py start --dev        # Verbose logging
python run_system.py start --skip-checks # Skip prerequisite checks
```

## ⚖️ Legal & Compliance

### ✅ What This Platform Does
- **Respects robots.txt** and platform rate limits
- **GDPR compliant** data handling with consent management
- **Secure storage** with encryption and audit logging
- **Ethical scraping** with configurable delays and respectful behavior

### ⚠️ User Responsibilities
- **Platform Terms**: Ensure compliance with eBay, Catawiki, and other platform ToS
- **Local Laws**: Comply with data protection regulations in your jurisdiction
- **Consent**: Obtain proper consent before contacting individuals
- **Usage Limits**: Respect rate limits and avoid aggressive scraping

### 🌍 GDPR Compliance Features
- **Data Minimization**: Only collect necessary information
- **Consent Tracking**: Granular permission management
- **Right to Access**: Data export functionality
- **Right to Erasure**: Automated deletion workflows
- **Data Portability**: Standard format exports
- **Audit Trails**: Complete activity logging

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

### Development Setup
```bash
# Install development dependencies
pip install -r requirements_dev.txt

# Run tests
pytest tests/ -v

# Run linting
flake8 src/ tests/
mypy src/

# Run security checks
bandit -r src/
```

## 📈 Project Status

- ✅ **Core Scraping Engine**: Production ready
- ✅ **CRM System**: Feature complete
- ✅ **Messaging Framework**: Multi-gateway support
- ✅ **GDPR Compliance**: Full implementation
- ✅ **API & Frontend**: Complete dashboard
- 🔄 **Advanced Analytics**: In development
- 📋 **Mobile App**: Planned

## 🙏 Acknowledgments

- **Open Source Community**: For the amazing tools and libraries
- **Numismatic Community**: For feedback and feature requests
- **Security Researchers**: For responsible disclosure of issues
- **Contributors**: Everyone who has helped improve this platform

## 📞 Support

- 📖 **Documentation**: [Full documentation](docs/)
- 🐛 **Bug Reports**: [GitHub Issues](https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper/issues)
- 💡 **Feature Requests**: [GitHub Discussions](https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper/discussions)
- 📧 **Email**: support@eurocoincollector.com
- 💬 **Community**: [Discord Server](https://discord.gg/eurocoincollector)

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

<div align="center">
  <p><strong>Built with ❤️ for the numismatic community</strong></p>
  <p>⭐ Star us on GitHub | 🍴 Fork for your own use | 📢 Share with collectors</p>
</div>

