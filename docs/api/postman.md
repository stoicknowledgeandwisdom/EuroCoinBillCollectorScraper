# Postman Collection Guide

This guide helps you get started with the Euro Coin Bill Collector Scraper API using our comprehensive Postman collection.

## 📦 Collection Overview

Our Postman collection includes:

- **50+ API endpoints** across all platform features
- **Pre-configured authentication** with automatic token refresh
- **Environment variables** for easy configuration switching
- **Automated tests** for response validation
- **Example requests** with realistic data
- **Error handling** examples for common scenarios

## 🚀 Quick Setup

### Step 1: Download Collection & Environment

Choose one of these methods to get the collection:

=== "Direct Download"
    1. Visit: [Collection Download Endpoint](/postman-collection)
    2. Download the collection JSON file
    3. Download the environment JSON file
    4. Import both files into Postman

=== "API Endpoint"
    ```bash
    # Get collection download links
    curl -X GET "https://api.eurocoinscollector.com/postman-collection"
    ```

=== "GitHub Repository"
    ```bash
    # Clone the repository and find the collection file
    git clone https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper.git
    cd EuroCoinBillCollectorScraper/docs/api/
    # Import postman-collection.json into Postman
    ```

### Step 2: Import into Postman

1. **Open Postman**
2. **Click "Import"** (top left)
3. **Select "Upload Files"**
4. **Choose both downloaded JSON files**:
   - `euro-coin-collector-api-collection.json`
   - `euro-coin-collector-environment.json`
5. **Click "Import"**

### Step 3: Configure Environment

1. **Select the imported environment** (top right dropdown)
2. **Click the eye icon** next to the environment name
3. **Update these variables**:

| Variable | Description | Example Value |
|----------|-------------|---------------|
| `base_url` | API base URL | `https://api.eurocoinscollector.com` |
| `api_token` | Your API token | `your_actual_api_token_here` |
| `api_version` | API version | `v1` |

!!! tip "Getting Your API Token"
    1. Visit your dashboard at [https://dashboard.eurocoinscollector.com](https://dashboard.eurocoinscollector.com)
    2. Go to **API Settings** → **Tokens**
    3. Click **Generate New Token**
    4. Copy the token and paste it in the environment variable

## 📋 Collection Structure

The collection is organized into logical sections:

### 🔧 System Endpoints
- Health checks and system status
- API documentation links
- Collection download endpoints

### 🔐 Authentication
- Token generation and refresh
- User session management
- Permission validation

### 🕷️ Scrapers
- Multi-platform scraping operations
- Job management and monitoring
- Results retrieval and filtering

### 👥 CRM
- Contact and lead management
- AI-powered lead scoring
- Customer segmentation

### 📱 Messaging
- Multi-channel communication
- Template management
- Delivery tracking

### 🤖 Automation
- Campaign management
- Workflow automation
- Analytics and reporting

### 🛡️ GDPR
- Data protection compliance
- Consent management
- Audit logging

### 📊 Analytics
- Performance metrics
- Insights and reporting
- Dashboard data

## 🔑 Authentication Setup

### Automatic Token Management

The collection includes automatic token refresh functionality:

```javascript
// Pre-request script (runs before each request)
if (pm.environment.get('token_expires_at')) {
    const expiresAt = new Date(pm.environment.get('token_expires_at'));
    const now = new Date();
    if (now >= expiresAt) {
        console.log('Token expired, refreshing...');
        // Automatic refresh logic
    }
}
```

### Manual Authentication

If you need to authenticate manually:

1. **Use the "Get API Token" request**
2. **Update credentials in request body**:
   ```json
   {
     "username": "your_username",
     "password": "your_password"
   }
   ```
3. **Send the request**
4. **Copy the returned token** to your environment

## 📝 Example Workflows

### Workflow 1: Complete Scraping Pipeline

1. **Start a Scraper**
   ```
   POST /api/v1/scrapers/ebay/start
   ```

2. **Monitor Progress**
   ```
   GET /api/v1/scrapers/{{job_id}}/status
   ```

3. **Retrieve Results**
   ```
   GET /api/v1/scrapers/{{job_id}}/results
   ```

### Workflow 2: CRM Lead Management

1. **Create Contact**
   ```
   POST /api/v1/crm/contacts
   ```

2. **Generate Lead Score**
   ```
   GET /api/v1/crm/leads/{{contact_id}}/score
   ```

3. **Start Automation Campaign**
   ```
   POST /api/v1/automation/campaigns
   ```

### Workflow 3: GDPR Compliance

1. **Update Consent**
   ```
   PUT /api/v1/gdpr/consent
   ```

2. **Export User Data**
   ```
   POST /api/v1/gdpr/data-export
   ```

3. **View Audit Log**
   ```
   GET /api/v1/gdpr/audit-log
   ```

## 🧪 Automated Testing

Each request includes automated tests:

### Response Validation
```javascript
pm.test('Status code should be successful', function () {
    pm.expect(pm.response.code).to.be.oneOf([200, 201, 202, 204]);
});

pm.test('Response time is acceptable', function () {
    pm.expect(pm.response.responseTime).to.be.below(5000);
});
```

### Data Validation
```javascript
pm.test('Response has required fields', function () {
    const jsonData = pm.response.json();
    pm.expect(jsonData).to.have.property('id');
    pm.expect(jsonData).to.have.property('created_at');
});
```

### Variable Storage
```javascript
// Store commonly used values
if (pm.response.json() && pm.response.json().id) {
    pm.environment.set('last_created_id', pm.response.json().id);
}
```

## 🔄 Environment Management

### Multiple Environments

Set up different environments for different stages:

#### Development Environment
```json
{
  "base_url": "http://localhost:8000",
  "api_version": "v1",
  "api_token": "dev_token_here"
}
```

#### Staging Environment
```json
{
  "base_url": "https://staging-api.eurocoinscollector.com",
  "api_version": "v1", 
  "api_token": "staging_token_here"
}
```

#### Production Environment
```json
{
  "base_url": "https://api.eurocoinscollector.com",
  "api_version": "v1",
  "api_token": "production_token_here"
}
```

### Dynamic Variables

The collection uses dynamic variables for flexibility:

| Variable | Purpose | Auto-Updated |
|----------|---------|--------------|
| `{{job_id}}` | Scraping job ID | ✅ |
| `{{contact_id}}` | CRM contact ID | ✅ |
| `{{campaign_id}}` | Campaign ID | ✅ |
| `{{message_id}}` | Message ID | ✅ |
| `{{last_created_id}}` | Last created resource | ✅ |

## 📊 Monitoring & Analytics

### Collection Runner

Use Postman's Collection Runner for:

- **Automated testing** of all endpoints
- **Performance monitoring** across requests
- **Data-driven testing** with CSV files
- **CI/CD integration** with Newman

### Performance Monitoring

Track key metrics:

- **Response times** for each endpoint
- **Success rates** across different environments
- **Error patterns** and failure points
- **Rate limiting** behavior

## 🚨 Error Handling

### Common Error Responses

The collection includes examples for:

#### Authentication Errors (401)
```json
{
  "error": "Unauthorized",
  "message": "Invalid or expired token",
  "code": 401
}
```

#### Rate Limiting (429)
```json
{
  "error": "Too Many Requests",
  "message": "Rate limit exceeded",
  "retry_after": 60
}
```

#### Validation Errors (422)
```json
{
  "error": "Validation Error",
  "details": [
    {
      "field": "email",
      "message": "Invalid email format"
    }
  ]
}
```

### Retry Logic

The collection includes automatic retry for:

- **Rate limited requests** (429 status)
- **Temporary server errors** (5xx status)
- **Network timeouts**

## 📚 Additional Resources

### Related Documentation
- [API Overview](overview.md) - Complete API documentation
- [Authentication Guide](authentication.md) - Detailed auth setup
- [Rate Limiting](../troubleshooting/common-issues.md#rate-limiting) - Rate limit guidance

### Video Tutorials
- [API Integration Video](https://www.loom.com/share/PLACEHOLDER-API-VIDEO-ID) - Complete walkthrough
- [Postman Setup Video](https://www.loom.com/share/PLACEHOLDER-POSTMAN-VIDEO-ID) - Step-by-step setup

### Community & Support
- [GitHub Discussions](https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper/discussions) - Community help
- [API Support](mailto:api-support@eurocoinscollector.com) - Technical support
- [Feature Requests](https://github.com/EuroCoinCollectorScraper/EuroCoinBillCollectorScraper/issues) - Request new features

## 🔄 Keep Collection Updated

### Automatic Updates

The collection checks for updates automatically:

```javascript
// Check for collection updates
const currentVersion = pm.environment.get('collection_version');
const latestVersion = pm.response.json().version;

if (currentVersion !== latestVersion) {
    console.log('Collection update available!');
    console.log('Download latest: https://api.eurocoinscollector.com/postman-collection');
}
```

### Manual Updates

1. **Check API changelog** for new endpoints
2. **Download latest collection** from the API
3. **Import updated collection** (will merge with existing)
4. **Update environment variables** if needed

---

*Last updated: December 2024*  
*Collection version: 1.0.0*

