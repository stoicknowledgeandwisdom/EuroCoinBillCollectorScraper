#!/usr/bin/env python3
"""
Pilot Launch & Iterative Improvement Validation Script
=====================================================

Runs limited scraper scope (≤ 3 sites) & 100 contacts to validate:
- Deliverability, consent capture, unsubscribe flow
- Collects feedback and logs issues for Sprint 2

Usage:
    python pilot_validation.py --config pilot_config.json
"""

import asyncio
import json
import logging
import sys
import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path
import sqlite3
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from scrapers import create_spider
from crm.gdpr.consent_manager import ConsentManager, ConsentType, ConsentStatus
from messaging.email_gateway import EmailGateway
from messaging.base_gateway import Message, MessageType
from crm.models import CommunicationChannel, ConsentScope

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('pilot_validation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class PilotValidationConfig:
    """Configuration for pilot validation test"""
    
    def __init__(self, config_file: str = "pilot_config.json"):
        self.config_file = config_file
        self.load_config()
    
    def load_config(self):
        """Load configuration from file or create default"""
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                config = json.load(f)
        else:
            config = self.create_default_config()
            self.save_config(config)
        
        # Scraper settings
        self.max_sites = config.get('max_sites', 3)
        self.max_contacts = config.get('max_contacts', 100)
        self.target_sites = config.get('target_sites', [
            'ebay', 'catawiki', 'forum_phpbb'
        ])
        
        # Email settings
        self.email_config = config.get('email_config', {})
        self.test_recipients = config.get('test_recipients', [])
        
        # Database settings
        self.pilot_db = config.get('pilot_db', 'pilot_validation.db')
        self.consent_db = config.get('consent_db', 'pilot_consent.db')
        
        # Validation settings
        self.validation_timeout = config.get('validation_timeout', 300)  # 5 minutes
        self.deliverability_check_delay = config.get('deliverability_check_delay', 60)  # 1 minute
        
        # GitHub issues
        self.github_config = config.get('github_config', {})
        
    def create_default_config(self) -> Dict[str, Any]:
        """Create default configuration"""
        return {
            "max_sites": 3,
            "max_contacts": 100,
            "target_sites": ["ebay", "catawiki", "forum_phpbb"],
            "email_config": {
                "smtp_host": "smtp.gmail.com",
                "smtp_port": 587,
                "username": "your-email@gmail.com",
                "password": "your-app-password",
                "from_email": "noreply@eurocoinbillcollector.com",
                "use_tls": True,
                "daily_limit": 100
            },
            "test_recipients": [
                "test1@example.com",
                "test2@example.com"
            ],
            "pilot_db": "data/pilot_validation.db",
            "consent_db": "data/pilot_consent.db",
            "validation_timeout": 300,
            "deliverability_check_delay": 60,
            "github_config": {
                "repo": "owner/repo",
                "token": "github_token_here",
                "project_board": "Sprint 2"
            }
        }
    
    def save_config(self, config: Dict[str, Any]):
        """Save configuration to file"""
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=2)
        logger.info(f"Configuration saved to {self.config_file}")

class ValidationResults:
    """Track validation results and issues"""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.end_time = None
        self.issues = []
        self.metrics = {}
        self.scraped_contacts = []
        self.email_results = {}
        self.consent_results = {}
        self.unsubscribe_results = {}
        
    def add_issue(self, category: str, title: str, description: str, severity: str = "medium"):
        """Add an issue to be logged"""
        issue = {
            "timestamp": datetime.now().isoformat(),
            "category": category,
            "title": title,
            "description": description,
            "severity": severity
        }
        self.issues.append(issue)
        logger.warning(f"Issue logged: {category} - {title}")
        
    def add_metric(self, name: str, value: Any):
        """Add a metric for reporting"""
        self.metrics[name] = value
        logger.info(f"Metric: {name} = {value}")
        
    def finish(self):
        """Mark validation as finished"""
        self.end_time = datetime.now()
        self.add_metric("total_duration_seconds", 
                       (self.end_time - self.start_time).total_seconds())

class PilotValidator:
    """Main pilot validation orchestrator"""
    
    def __init__(self, config: PilotValidationConfig):
        self.config = config
        self.results = ValidationResults()
        self.consent_manager = None
        self.email_gateway = None
        
    async def run_validation(self):
        """Run complete pilot validation"""
        logger.info("=== Starting Pilot Validation ===")
        
        try:
            # Initialize components
            await self.initialize_components()
            
            # Phase 1: Limited scraping
            scraped_contacts = await self.run_limited_scraping()
            
            # Phase 2: Consent capture validation
            await self.validate_consent_capture(scraped_contacts[:10])  # Test with 10 contacts
            
            # Phase 3: Email deliverability
            await self.validate_email_deliverability()
            
            # Phase 4: Unsubscribe flow
            await self.validate_unsubscribe_flow()
            
            # Phase 5: Generate report and GitHub issues
            await self.generate_validation_report()
            
        except Exception as e:
            self.results.add_issue("system", "Validation Failed", str(e), "high")
            logger.error(f"Validation failed: {e}")
        finally:
            self.results.finish()
            await self.log_github_issues()
    
    async def initialize_components(self):
        """Initialize validation components"""
        logger.info("Initializing validation components...")
        
        # Initialize consent manager with proper directory
        os.makedirs(os.path.dirname(self.config.consent_db) or '.', exist_ok=True)
        self.consent_manager = ConsentManager(
            db_path=self.config.consent_db,
            smtp_config=self.config.email_config
        )
        
        # Initialize email gateway
        self.email_gateway = EmailGateway(self.config.email_config)
        
        # Create pilot database
        self.setup_pilot_database()
        
        logger.info("Components initialized successfully")
    
    def setup_pilot_database(self):
        """Setup pilot validation database"""
        with sqlite3.connect(self.config.pilot_db) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pilot_contacts (
                    id INTEGER PRIMARY KEY,
                    name TEXT,
                    email TEXT,
                    phone TEXT,
                    source TEXT,
                    tags TEXT,
                    scraped_at TEXT,
                    validation_status TEXT DEFAULT 'pending'
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS validation_emails (
                    id INTEGER PRIMARY KEY,
                    recipient TEXT,
                    subject TEXT,
                    content TEXT,
                    sent_at TEXT,
                    message_id TEXT,
                    delivery_status TEXT DEFAULT 'pending',
                    opened_at TEXT,
                    clicked_at TEXT,
                    unsubscribed_at TEXT
                )
            """)
            
    async def run_limited_scraping(self) -> List[Dict[str, Any]]:
        """Run limited scraping with 3 sites and max 100 contacts"""
        logger.info(f"Starting limited scraping: {self.config.target_sites}")
        
        all_contacts = []
        
        for site_type in self.config.target_sites[:self.config.max_sites]:
            try:
                logger.info(f"Scraping {site_type}...")
                
                # Create spider with limited scope
                spider = create_spider(
                    site_type,
                    database_url=f"sqlite:///{self.config.pilot_db}",
                    rate_limit=2.0,  # Conservative rate limiting
                    max_retries=3
                )
                
                # Override start URLs to limit scope
                start_urls = spider.get_start_urls()
                limited_urls = start_urls[:10]  # Limit to 10 URLs per site
                spider.start_urls = limited_urls
                
                # Run spider
                await spider.run()
                
                # Count scraped contacts for this site
                site_contacts = self.get_scraped_contacts_by_source(site_type)
                all_contacts.extend(site_contacts)
                
                self.results.add_metric(f"{site_type}_contacts_scraped", len(site_contacts))
                self.results.add_metric(f"{site_type}_failed_urls", len(spider.failed_urls))
                
                if spider.failed_urls:
                    self.results.add_issue(
                        "scraping",
                        f"{site_type} scraping failures",
                        f"Failed URLs: {list(spider.failed_urls)[:5]}",
                        "medium"
                    )
                
                # Stop if we've reached contact limit
                if len(all_contacts) >= self.config.max_contacts:
                    break
                    
            except Exception as e:
                self.results.add_issue(
                    "scraping",
                    f"{site_type} scraping error",
                    str(e),
                    "high"
                )
        
        # Truncate to max contacts
        all_contacts = all_contacts[:self.config.max_contacts]
        self.results.scraped_contacts = all_contacts
        self.results.add_metric("total_contacts_scraped", len(all_contacts))
        
        logger.info(f"Scraping completed: {len(all_contacts)} contacts")
        return all_contacts
    
    def get_scraped_contacts_by_source(self, source: str) -> List[Dict[str, Any]]:
        """Get scraped contacts from database by source"""
        contacts = []
        
        with sqlite3.connect(self.config.pilot_db) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM pilot_contacts WHERE source = ? ORDER BY scraped_at DESC",
                (source,)
            )
            
            for row in cursor.fetchall():
                contacts.append(dict(row))
        
        return contacts
    
    async def validate_consent_capture(self, test_contacts: List[Dict[str, Any]]):
        """Validate GDPR consent capture flow"""
        logger.info("Validating consent capture flow...")
        
        consent_success = 0
        consent_failures = []
        
        for contact in test_contacts:
            try:
                email = contact.get('email')
                if not email or '@' not in email:
                    continue
                
                # Create consent record
                consent_record = self.consent_manager.create_consent_record(
                    user_id=email,
                    consent_type=ConsentType.MARKETING,
                    purpose="Email marketing for coin collecting offers",
                    opt_in_method="pilot_validation",
                    expires_days=365
                )
                
                # Test double opt-in flow
                consent_data = {
                    'user_id': email,
                    'consent_type': ConsentType.MARKETING,
                    'purpose': "Email marketing for coin collecting offers",
                    'opt_in_method': "pilot_validation"
                }
                
                token = self.consent_manager.initiate_double_optin(email, consent_data)
                
                # Simulate confirmation (in real scenario, user would click link)
                confirmed = self.consent_manager.confirm_double_optin(token)
                
                if confirmed:
                    consent_success += 1
                else:
                    consent_failures.append(f"Failed to confirm consent for {email}")
                
            except Exception as e:
                consent_failures.append(f"Consent error for {contact.get('email', 'unknown')}: {str(e)}")
        
        self.results.consent_results = {
            'success_count': consent_success,
            'failure_count': len(consent_failures),
            'failures': consent_failures
        }
        
        self.results.add_metric("consent_success_rate", 
                               consent_success / len(test_contacts) if test_contacts else 0)
        
        if consent_failures:
            self.results.add_issue(
                "consent",
                "Consent capture failures",
                f"Failed consent captures: {consent_failures[:3]}",
                "medium"
            )
    
    async def validate_email_deliverability(self):
        """Validate email deliverability"""
        logger.info("Validating email deliverability...")
        
        if not self.config.test_recipients:
            self.results.add_issue(
                "email",
                "No test recipients configured",
                "Cannot test deliverability without test email addresses",
                "high"
            )
            return
        
        delivery_results = []
        
        for recipient in self.config.test_recipients:
            try:
                # Create test message
                message = Message(
                    content=self.create_test_email_content(),
                    message_type=MessageType.TEXT,
                    recipient=recipient,
                    subject="Pilot Test: EuroCoinBillCollector Newsletter"
                )
                
                # Send message
                response = await self.email_gateway.send_message(message)
                
                result = {
                    'recipient': recipient,
                    'success': response.success,
                    'message_id': response.message_id,
                    'error': response.error,
                    'sent_at': datetime.now().isoformat()
                }
                
                delivery_results.append(result)
                
                # Log to validation database
                self.log_validation_email(result)
                
            except Exception as e:
                delivery_results.append({
                    'recipient': recipient,
                    'success': False,
                    'error': str(e),
                    'sent_at': datetime.now().isoformat()
                })
        
        # Calculate delivery metrics
        successful_deliveries = sum(1 for r in delivery_results if r['success'])
        delivery_rate = successful_deliveries / len(delivery_results)
        
        self.results.email_results = {
            'delivery_rate': delivery_rate,
            'total_sent': len(delivery_results),
            'successful': successful_deliveries,
            'failed': len(delivery_results) - successful_deliveries,
            'details': delivery_results
        }
        
        self.results.add_metric("email_delivery_rate", delivery_rate)
        
        if delivery_rate < 0.9:  # Less than 90% delivery rate
            self.results.add_issue(
                "email",
                "Low email delivery rate",
                f"Delivery rate: {delivery_rate:.2%}. Failed deliveries: {len(delivery_results) - successful_deliveries}",
                "high" if delivery_rate < 0.5 else "medium"
            )
    
    def create_test_email_content(self) -> str:
        """Create test email content with unsubscribe link"""
        return """
Subject: Welcome to EuroCoinBillCollector Newsletter

Dear Collector,

This is a pilot test email to validate our email delivery system.

We're excited to share the latest updates about:
- Rare Euro coin discoveries
- Collector marketplace insights  
- Upcoming numismatic events

This email contains an unsubscribe link for testing purposes:
[UNSUBSCRIBE_LINK]

Best regards,
EuroCoinBillCollector Team

---
This is a test email for system validation.
To unsubscribe from future emails, click here: https://eurocoinbillcollector.com/unsubscribe?token=TEST_TOKEN
        """
    
    def log_validation_email(self, result: Dict[str, Any]):
        """Log validation email to database"""
        with sqlite3.connect(self.config.pilot_db) as conn:
            conn.execute("""
                INSERT INTO validation_emails 
                (recipient, subject, content, sent_at, message_id, delivery_status)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                result['recipient'],
                "Pilot Test: EuroCoinBillCollector Newsletter",
                "Test email content",
                result['sent_at'],
                result.get('message_id'),
                'delivered' if result['success'] else 'failed'
            ))
    
    async def validate_unsubscribe_flow(self):
        """Validate unsubscribe flow"""
        logger.info("Validating unsubscribe flow...")
        
        unsubscribe_results = []
        
        # Test unsubscribe for test recipients
        for recipient in self.config.test_recipients[:2]:  # Test with 2 recipients
            try:
                # Create a consent record first
                consent_record = self.consent_manager.create_consent_record(
                    user_id=recipient,
                    consent_type=ConsentType.MARKETING,
                    purpose="Email marketing for coin collecting offers",
                    opt_in_method="pilot_test"
                )
                
                # Grant consent
                self.consent_manager.grant_consent(consent_record.id)
                
                # Test withdrawal
                withdrawn = self.consent_manager.withdraw_consent(
                    user_id=recipient,
                    consent_type=ConsentType.MARKETING
                )
                
                result = {
                    'recipient': recipient,
                    'unsubscribe_success': withdrawn,
                    'tested_at': datetime.now().isoformat()
                }
                
                unsubscribe_results.append(result)
                
            except Exception as e:
                unsubscribe_results.append({
                    'recipient': recipient,
                    'unsubscribe_success': False,
                    'error': str(e),
                    'tested_at': datetime.now().isoformat()
                })
        
        # Calculate unsubscribe metrics
        successful_unsubscribes = sum(1 for r in unsubscribe_results if r.get('unsubscribe_success'))
        unsubscribe_rate = successful_unsubscribes / len(unsubscribe_results) if unsubscribe_results else 0
        
        self.results.unsubscribe_results = {
            'success_rate': unsubscribe_rate,
            'total_tested': len(unsubscribe_results),
            'successful': successful_unsubscribes,
            'details': unsubscribe_results
        }
        
        self.results.add_metric("unsubscribe_success_rate", unsubscribe_rate)
        
        if unsubscribe_rate < 1.0:  # Should be 100% successful
            self.results.add_issue(
                "unsubscribe",
                "Unsubscribe flow failures",
                f"Unsubscribe success rate: {unsubscribe_rate:.2%}",
                "high"
            )
    
    async def generate_validation_report(self):
        """Generate comprehensive validation report"""
        logger.info("Generating validation report...")
        
        report = {
            "validation_summary": {
                "start_time": self.results.start_time.isoformat(),
                "end_time": self.results.end_time.isoformat() if self.results.end_time else None,
                "duration_seconds": self.results.metrics.get("total_duration_seconds"),
                "total_issues": len(self.results.issues),
                "high_severity_issues": len([i for i in self.results.issues if i['severity'] == 'high'])
            },
            "scraping_results": {
                "total_contacts": self.results.metrics.get("total_contacts_scraped", 0),
                "sites_tested": len(self.config.target_sites),
                "contacts_per_site": {
                    site: self.results.metrics.get(f"{site}_contacts_scraped", 0)
                    for site in self.config.target_sites
                }
            },
            "consent_validation": self.results.consent_results,
            "email_deliverability": self.results.email_results,
            "unsubscribe_validation": self.results.unsubscribe_results,
            "issues": self.results.issues,
            "metrics": self.results.metrics
        }
        
        # Save report to file
        report_file = f"pilot_validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Validation report saved to {report_file}")
        
        # Print summary
        self.print_validation_summary(report)
    
    def print_validation_summary(self, report: Dict[str, Any]):
        """Print validation summary to console"""
        print("\n" + "="*60)
        print("PILOT VALIDATION SUMMARY")
        print("="*60)
        
        summary = report["validation_summary"]
        duration = summary.get('duration_seconds', 0) or 0
        print(f"Duration: {duration:.1f} seconds")
        print(f"Total Issues: {summary['total_issues']}")
        print(f"High Severity Issues: {summary['high_severity_issues']}")
        
        print(f"\nScraping Results:")
        scraping = report["scraping_results"]
        print(f"  Total Contacts: {scraping['total_contacts']}")
        print(f"  Sites Tested: {scraping['sites_tested']}")
        
        print(f"\nEmail Deliverability:")
        email = report.get("email_deliverability", {})
        if email:
            print(f"  Delivery Rate: {email.get('delivery_rate', 0):.2%}")
            print(f"  Successful: {email.get('successful', 0)}/{email.get('total_sent', 0)}")
        
        print(f"\nConsent Capture:")
        consent = report.get("consent_validation", {})
        if consent:
            print(f"  Success Rate: {consent.get('success_count', 0)}/{consent.get('success_count', 0) + consent.get('failure_count', 0)}")
        
        print(f"\nUnsubscribe Flow:")
        unsub = report.get("unsubscribe_validation", {})
        if unsub:
            print(f"  Success Rate: {unsub.get('success_rate', 0):.2%}")
        
        if report["issues"]:
            print(f"\nTop Issues:")
            for issue in report["issues"][:5]:
                print(f"  [{issue['severity'].upper()}] {issue['title']}")
        
        print("="*60)
    
    async def log_github_issues(self):
        """Log issues to GitHub Projects board for Sprint 2"""
        if not self.config.github_config.get('token'):
            logger.warning("GitHub token not configured, skipping issue creation")
            return
        
        logger.info("Logging issues to GitHub Projects board...")
        
        try:
            # This would integrate with GitHub API to create issues
            # For now, just log the issues that would be created
            
            for issue in self.results.issues:
                if issue['severity'] in ['high', 'medium']:
                    github_issue = {
                        'title': f"[Pilot] {issue['title']}",
                        'body': f"""
**Category:** {issue['category']}
**Severity:** {issue['severity']}
**Timestamp:** {issue['timestamp']}

**Description:**
{issue['description']}

**Context:**
This issue was identified during pilot validation testing with limited scraper scope.

**Sprint:** Sprint 2
**Labels:** pilot-validation, {issue['category']}, {issue['severity']}-severity
                        """.strip(),
                        'labels': ['pilot-validation', issue['category'], f"{issue['severity']}-severity"]
                    }
                    
                    logger.info(f"Would create GitHub issue: {github_issue['title']}")
                    
                    # TODO: Implement actual GitHub API integration
                    # github_api.create_issue(self.config.github_config['repo'], github_issue)
            
        except Exception as e:
            logger.error(f"Failed to log GitHub issues: {e}")

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run pilot validation for EuroCoinBillCollector')
    parser.add_argument('--config', default='pilot_config.json', 
                       help='Configuration file path')
    parser.add_argument('--dry-run', action='store_true',
                       help='Run validation without sending actual emails')
    
    args = parser.parse_args()
    
    # Load configuration
    config = PilotValidationConfig(args.config)
    
    # Dry run modifications
    if args.dry_run:
        logger.info("Running in DRY RUN mode - no emails will be sent")
        config.test_recipients = []
    
    # Run validation
    validator = PilotValidator(config)
    await validator.run_validation()
    
    logger.info("Pilot validation completed")

if __name__ == "__main__":
    asyncio.run(main())

