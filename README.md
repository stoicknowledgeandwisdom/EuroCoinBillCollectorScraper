# EuroCoinBillCollectorScraper

A comprehensive web scraping and automation platform for European coin and bill collector market intelligence.

## Project Structure

```
/docs              → Project documentation & GDPR artefacts
/src
  /common         → Shared utilities, logging, config loader
  /scrapers       → Website-specific spiders & anti-bot modules
  /messaging      → API wrappers (e-mail, FB, IG, X, WA, TG, eBay ...)
  /automation     → Scheduler & campaign orchestration
  /crm            → Database models, consent, lead-scoring logic
  /ui             → Dashboard front-end (React) + back-end API (FastAPI)
/tests            → Pytest suites, sample fixtures
/infra            → Docker, CI, secrets templates
/data             → Local cache (encrypted), DO NOT commit to git
/scripts          → One-off utilities (DB migrate, seed, export)
```

## Getting Started

This project is structured to support a full-stack application with the following components:

- **Web Scraping**: Intelligent scrapers with anti-bot protection
- **Messaging Integration**: Multi-platform communication (Email, Social Media, eBay)
- **Automation**: Campaign orchestration and scheduling
- **CRM**: Lead management with GDPR compliance
- **Dashboard**: React frontend with FastAPI backend

## Security & Compliance

- All sensitive data is excluded from version control
- GDPR compliance documentation available in `/docs`
- Encrypted local cache in `/data` (not committed)
- Secret management templates in `/infra`

## Development

1. Clone this repository
2. Set up your development environment
3. Install dependencies
4. Configure secrets using templates from `/infra`
5. Run tests with pytest

**Note**: The `/data` directory is for local encrypted cache only and should never be committed to version control.

