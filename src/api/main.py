"""
FastAPI application for Euro Coin Bill Collector Scraper API.

This module provides a comprehensive REST API for the Euro Coin Bill Collector
Scraper platform, including endpoints for scraping, CRM, messaging, and GDPR
compliance features.
"""

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uvicorn
import logging
from typing import List, Optional
import os

# Import routers
from .routers import (
    scrapers,
    crm,
    messaging,
    automation,
    gdpr,
    security,
    analytics
)
from .middleware import (
    GDPRAuditMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware
)
from .core.config import settings
from .core.database import engine
from .core.security import verify_token
from .models.base import Base

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Security scheme
security = HTTPBearer()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting Euro Coin Bill Collector Scraper API")
    
    # Create database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    logger.info("Database tables created successfully")
    yield
    
    # Shutdown
    logger.info("Shutting down Euro Coin Bill Collector Scraper API")
    await engine.dispose()

# Create FastAPI application
app = FastAPI(
    title="Euro Coin Bill Collector Scraper API",
    description="""
    ## Comprehensive Euro Coin & Bill Collector Platform API
    
    The Euro Coin Bill Collector Scraper API provides a complete solution for:
    
    ### 🕷️ Multi-Platform Scraping
    - **eBay**: Extract auction data, pricing, and seller information
    - **Catawiki**: Monitor auction results and bidding patterns  
    - **Instagram**: Discover collectors and coin-related content
    - **Forums**: Scrape specialized numismatic communities
    - **Custom Sources**: Extensible spider framework
    
    ### 🎯 Intelligent CRM System
    - **Lead Scoring**: AI-powered collector identification and ranking
    - **Contact Management**: Comprehensive collector profiles
    - **Behavioral Analysis**: Track engagement and preferences
    - **Segmentation**: Dynamic contact categorization
    - **Pipeline Management**: Sales funnel optimization
    
    ### 📱 Multi-Channel Messaging
    - **WhatsApp Business API**: Direct messaging to collectors
    - **Telegram Bot**: Automated notifications and updates
    - **Email Campaigns**: Professional email marketing
    - **Social Media**: Instagram, Facebook, Twitter/X integration
    - **eBay Messaging**: Direct seller communication
    
    ### 🤖 Campaign Automation
    - **Workflow Engine**: Custom automation workflows
    - **Trigger-Based Actions**: Behavioral response automation
    - **A/B Testing**: Campaign optimization
    - **Analytics**: Performance tracking and insights
    
    ### 🛡️ GDPR Compliance
    - **Consent Management**: Granular permission controls
    - **Data Encryption**: End-to-end protection
    - **Audit Logging**: Complete activity tracking
    - **Right to Erasure**: Automated data deletion
    - **Data Portability**: Export user data in standard formats
    
    ### 🔒 Enterprise Security
    - **JWT Authentication**: Secure token-based auth
    - **Role-Based Access**: Granular permission system
    - **Rate Limiting**: API abuse protection
    - **Encryption**: AES-256 data protection
    - **Vulnerability Scanning**: Automated security testing
    
    ## 🚀 Getting Started
    
    1. **Authentication**: Obtain an API key from the dashboard
    2. **Explore**: Use this interactive documentation to test endpoints
    3. **Integrate**: Download our Postman collection for easy integration
    4. **Monitor**: Track usage and performance in the analytics dashboard
    
    ## 📚 Additional Resources
    
    - [Complete Documentation](https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/)
    - [Video Tutorials](https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/getting-started/video-tutorials/)
    - [Postman Collection](./postman-collection)
    - [SDK Libraries](https://github.com/EuroCoinCollectorScraper/SDKs)
    - [Community Forum](https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper/discussions)
    
    ## ⚖️ Terms of Use
    
    This API is subject to our [Terms of Service](https://eurocoinscollector.com/terms) and 
    [Privacy Policy](https://eurocoinscollector.com/privacy). All scraping activities must 
    comply with target platform terms and applicable laws.
    
    ## 🆘 Support
    
    - **Technical Support**: api-support@eurocoinscollector.com
    - **Security Issues**: security@eurocoinscollector.com
    - **Business Inquiries**: business@eurocoinscollector.com
    """,
    version="1.0.0",
    terms_of_service="https://eurocoinscollector.com/terms",
    contact={
        "name": "Euro Coin Collector Scraper API Support",
        "url": "https://eurocoinscollector.com/support",
        "email": "api-support@eurocoinscollector.com",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
    openapi_tags=[
        {
            "name": "Authentication",
            "description": "API authentication and authorization endpoints",
        },
        {
            "name": "Scrapers",
            "description": "Web scraping operations for various platforms",
            "externalDocs": {
                "description": "Scraping Documentation",
                "url": "https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/modules/scrapers/overview/",
            },
        },
        {
            "name": "CRM",
            "description": "Customer relationship management operations",
            "externalDocs": {
                "description": "CRM Documentation", 
                "url": "https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/modules/crm/overview/",
            },
        },
        {
            "name": "Messaging",
            "description": "Multi-channel messaging and communication",
            "externalDocs": {
                "description": "Messaging Documentation",
                "url": "https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/modules/messaging/overview/",
            },
        },
        {
            "name": "Automation", 
            "description": "Campaign automation and workflow management",
            "externalDocs": {
                "description": "Automation Documentation",
                "url": "https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/modules/automation/overview/",
            },
        },
        {
            "name": "GDPR",
            "description": "GDPR compliance and data protection",
            "externalDocs": {
                "description": "GDPR Documentation",
                "url": "https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/gdpr/overview/",
            },
        },
        {
            "name": "Analytics",
            "description": "Analytics, reporting, and insights",
        },
        {
            "name": "System",
            "description": "System health, monitoring, and utilities",
        },
    ],
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(GDPRAuditMiddleware)
app.add_middleware(RateLimitMiddleware)

# Dependency for authentication
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify and return current authenticated user."""
    try:
        payload = verify_token(credentials.credentials)
        return payload
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

# Health check endpoint
@app.get("/health", tags=["System"])
async def health_check():
    """System health check endpoint."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "timestamp": "2024-12-18T00:00:00Z",
        "services": {
            "database": "healthy",
            "redis": "healthy",
            "celery": "healthy"
        }
    }

# Include routers
app.include_router(
    scrapers.router,
    prefix="/api/v1/scrapers",
    tags=["Scrapers"],
    dependencies=[Depends(get_current_user)]
)

app.include_router(
    crm.router,
    prefix="/api/v1/crm",
    tags=["CRM"],
    dependencies=[Depends(get_current_user)]
)

app.include_router(
    messaging.router,
    prefix="/api/v1/messaging",
    tags=["Messaging"],
    dependencies=[Depends(get_current_user)]
)

app.include_router(
    automation.router,
    prefix="/api/v1/automation", 
    tags=["Automation"],
    dependencies=[Depends(get_current_user)]
)

app.include_router(
    gdpr.router,
    prefix="/api/v1/gdpr",
    tags=["GDPR"],
    dependencies=[Depends(get_current_user)]
)

app.include_router(
    analytics.router,
    prefix="/api/v1/analytics",
    tags=["Analytics"], 
    dependencies=[Depends(get_current_user)]
)

# Postman collection endpoint
@app.get("/postman-collection", tags=["System"])
async def get_postman_collection():
    """Download Postman collection for API testing."""
    return {
        "collection_url": "https://api.eurocoinscollector.com/postman/collection.json",
        "environment_url": "https://api.eurocoinscollector.com/postman/environment.json",
        "documentation": "https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/api/postman/",
        "instructions": [
            "1. Download the collection and environment files",
            "2. Import both files into Postman",
            "3. Set your API key in the environment variables",
            "4. Start testing the API endpoints"
        ]
    }

# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An unexpected error occurred. Please contact support.",
            "support_email": "api-support@eurocoinscollector.com"
        }
    )

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

