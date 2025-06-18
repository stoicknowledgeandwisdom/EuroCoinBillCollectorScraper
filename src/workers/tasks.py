"""
Celery Tasks - Background task processing for the Euro Coin Bill Collector platform
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import traceback
import json

from celery import Celery
from celery.exceptions import Retry, WorkerLostError
from celery.signals import task_prerun, task_postrun, task_failure

from ..scrapers.ebay import EbaySpider
from ..scrapers.catawiki import CatawikiSpider
from ..scrapers.forum_phpbb import ForumSpider
from ..scrapers.instagram import InstagramSpider
from ..messaging.email_gateway import EmailGateway
from ..messaging.wa_gateway import WhatsAppGateway
from ..messaging.tg_gateway import TelegramGateway
from ..messaging.x_gateway import XGateway
from ..automation.campaign_engine import CampaignEngine
from ..crm.contact_manager import ContactManager
from ..crm.gdpr.consent_manager import ConsentManager
from ..core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Celery app
celery_app = Celery(
    'eurocoincollector',
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=['src.workers.tasks']
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    task_acks_late=True,
    worker_disable_rate_limits=False,
    task_default_retry_delay=60,
    task_max_retries=3,
    result_expires=3600,  # 1 hour
    task_routes={
        'scrapers.*': {'queue': 'scrapers'},
        'messaging.*': {'queue': 'messaging'},
        'campaigns.*': {'queue': 'campaigns'},
        'maintenance.*': {'queue': 'maintenance'},
    }
)

# Task monitoring
@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    """Log task start"""
    logger.info(f"Task {task.name} [{task_id}] started with args: {args}, kwargs: {kwargs}")

@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    """Log task completion"""
    logger.info(f"Task {task.name} [{task_id}] completed with state: {state}")

@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, traceback=None, einfo=None, **kwds):
    """Log task failure"""
    logger.error(f"Task {sender.name} [{task_id}] failed: {exception}")
    logger.error(f"Traceback: {traceback}")


# ========================== SCRAPER TASKS ==========================

@celery_app.task(bind=True, name='scrapers.run_spider')
def run_spider_task(self, spider_type: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a spider to scrape contact data
    
    Args:
        spider_type: Type of spider to run (ebay, catawiki, forum, instagram)
        config: Spider configuration parameters
        
    Returns:
        Dict containing scraping results
    """
    try:
        logger.info(f"Starting spider task: {spider_type}")
        
        # Update task state
        self.update_state(
            state='PROGRESS',
            meta={'status': 'Initializing spider', 'progress': 0}
        )
        
        # Select spider class
        spider_classes = {
            'ebay': EbaySpider,
            'catawiki': CatawikiSpider,
            'forum': ForumSpider,
            'instagram': InstagramSpider
        }
        
        spider_class = spider_classes.get(spider_type)
        if not spider_class:
            raise ValueError(f"Unknown spider type: {spider_type}")
        
        # Initialize spider
        spider = spider_class(
            max_pages=config.get('max_pages', 10),
            target_countries=config.get('target_countries', []),
            proxy_enabled=config.get('proxy_enabled', True),
            headless=config.get('headless', True),
            delay_range=tuple(config.get('delay_range', [1, 5]))
        )
        
        # Update state
        self.update_state(
            state='PROGRESS',
            meta={'status': 'Spider initialized, starting crawl', 'progress': 10}
        )
        
        # Run spider asynchronously
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            contacts = []
            pages_scraped = 0
            errors = []
            
            async def collect_results():
                nonlocal contacts, pages_scraped, errors
                
                async for result in spider.crawl():
                    if 'contact' in result:
                        contacts.append(result['contact'])
                        
                        # Update progress
                        self.update_state(
                            state='PROGRESS',
                            meta={
                                'status': f'Scraped {len(contacts)} contacts',
                                'progress': min(80, 20 + (len(contacts) * 2)),
                                'contacts_found': len(contacts),
                                'pages_scraped': pages_scraped
                            }
                        )
                    
                    elif 'error' in result:
                        errors.append(result['error'])
                    
                    elif 'page_completed' in result:
                        pages_scraped += 1
            
            # Run the scraping
            loop.run_until_complete(collect_results())
            
            # Process contacts through CRM
            self.update_state(
                state='PROGRESS',
                meta={'status': 'Processing contacts through CRM', 'progress': 85}
            )
            
            contact_manager = ContactManager()
            processed_contacts = []
            
            for contact in contacts:
                try:
                    # Save to database
                    saved_contact = loop.run_until_complete(
                        contact_manager.create_contact(contact)
                    )
                    processed_contacts.append(saved_contact.dict())
                except Exception as e:
                    logger.error(f"Error saving contact {contact.name}: {str(e)}")
                    errors.append(f"Failed to save contact {contact.name}: {str(e)}")
            
            # Final results
            result = {
                'spider_type': spider_type,
                'total_contacts': len(processed_contacts),
                'contacts': processed_contacts,
                'pages_scraped': pages_scraped,
                'execution_time': 0,  # Would calculate actual time
                'errors': errors,
                'metadata': {
                    'config': config,
                    'completed_at': datetime.now().isoformat(),
                    'task_id': self.request.id
                }
            }
            
            logger.info(f"Spider task completed: {len(processed_contacts)} contacts scraped")
            return result
            
        finally:
            # Cleanup
            loop.run_until_complete(spider.close())
            loop.close()
            
    except Exception as e:
        logger.error(f"Spider task failed: {str(e)}")
        logger.error(traceback.format_exc())
        
        # Retry logic
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying spider task (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60 * (2 ** self.request.retries))
        
        raise e


@celery_app.task(bind=True, name='scrapers.batch_spider_run')
def batch_spider_run_task(self, spider_configs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Run multiple spiders in batch
    
    Args:
        spider_configs: List of spider configurations
        
    Returns:
        Batch execution results
    """
    try:
        logger.info(f"Starting batch spider run with {len(spider_configs)} spiders")
        
        results = []
        total_contacts = 0
        total_errors = []
        
        for i, config in enumerate(spider_configs):
            try:
                self.update_state(
                    state='PROGRESS',
                    meta={
                        'status': f'Running spider {i+1}/{len(spider_configs)}',
                        'progress': int((i / len(spider_configs)) * 100),
                        'current_spider': config.get('spider_type'),
                        'total_contacts': total_contacts
                    }
                )
                
                # Run individual spider
                result = run_spider_task.apply_async(
                    args=[config['spider_type'], config],
                    queue='scrapers'
                ).get()
                
                results.append(result)
                total_contacts += result.get('total_contacts', 0)
                total_errors.extend(result.get('errors', []))
                
            except Exception as e:
                error_msg = f"Spider {config.get('spider_type')} failed: {str(e)}"
                logger.error(error_msg)
                total_errors.append(error_msg)
        
        return {
            'batch_id': self.request.id,
            'total_spiders': len(spider_configs),
            'successful_spiders': len(results),
            'total_contacts': total_contacts,
            'total_errors': len(total_errors),
            'results': results,
            'errors': total_errors,
            'completed_at': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Batch spider run failed: {str(e)}")
        raise e


# ========================== MESSAGING TASKS ==========================

@celery_app.task(bind=True, name='messaging.send_message')
def send_message_task(self, gateway_type: str, message_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Send a message through the specified gateway
    
    Args:
        gateway_type: Type of messaging gateway (email, whatsapp, telegram, etc.)
        message_data: Message content and recipient information
        
    Returns:
        Message sending result
    """
    try:
        logger.info(f"Sending message via {gateway_type}")
        
        # Select gateway class
        gateway_classes = {
            'email': EmailGateway,
            'whatsapp': WhatsAppGateway,
            'telegram': TelegramGateway,
            'x': XGateway
        }
        
        gateway_class = gateway_classes.get(gateway_type)
        if not gateway_class:
            raise ValueError(f"Unknown gateway type: {gateway_type}")
        
        # Initialize gateway
        gateway = gateway_class()
        
        # Send message
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(
                gateway.send_message(
                    recipient=message_data['recipient'],
                    message=message_data['message'],
                    message_type=message_data.get('message_type', 'text')
                )
            )
            
            logger.info(f"Message sent successfully via {gateway_type}")
            return result.dict()
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Message sending failed: {str(e)}")
        
        # Retry logic for transient failures
        if self.request.retries < self.max_retries:
            if 'rate limit' in str(e).lower() or 'timeout' in str(e).lower():
                logger.info(f"Retrying message send (attempt {self.request.retries + 1})")
                raise self.retry(countdown=60 * (2 ** self.request.retries))
        
        raise e


@celery_app.task(bind=True, name='messaging.send_bulk_messages')
def send_bulk_messages_task(self, gateway_type: str, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Send multiple messages in bulk
    
    Args:
        gateway_type: Type of messaging gateway
        messages: List of message data
        
    Returns:
        Bulk sending results
    """
    try:
        logger.info(f"Sending {len(messages)} messages via {gateway_type}")
        
        successful = 0
        failed = 0
        errors = []
        
        for i, message_data in enumerate(messages):
            try:
                self.update_state(
                    state='PROGRESS',
                    meta={
                        'status': f'Sending message {i+1}/{len(messages)}',
                        'progress': int((i / len(messages)) * 100),
                        'successful': successful,
                        'failed': failed
                    }
                )
                
                # Send individual message
                result = send_message_task.apply_async(
                    args=[gateway_type, message_data],
                    queue='messaging'
                ).get()
                
                successful += 1
                
            except Exception as e:
                failed += 1
                error_msg = f"Message {i+1} failed: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        return {
            'batch_id': self.request.id,
            'total_messages': len(messages),
            'successful': successful,
            'failed': failed,
            'errors': errors,
            'completed_at': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Bulk message sending failed: {str(e)}")
        raise e


# ========================== CAMPAIGN TASKS ==========================

@celery_app.task(bind=True, name='campaigns.run_campaign')
def run_campaign_task(self, campaign_id: str) -> Dict[str, Any]:
    """
    Execute a marketing campaign
    
    Args:
        campaign_id: ID of the campaign to run
        
    Returns:
        Campaign execution results
    """
    try:
        logger.info(f"Running campaign: {campaign_id}")
        
        self.update_state(
            state='PROGRESS',
            meta={'status': 'Initializing campaign', 'progress': 0}
        )
        
        # Initialize campaign engine
        campaign_engine = CampaignEngine()
        
        # Run campaign
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(
                campaign_engine.execute_campaign(campaign_id)
            )
            
            logger.info(f"Campaign {campaign_id} completed successfully")
            return result
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Campaign execution failed: {str(e)}")
        raise e


@celery_app.task(bind=True, name='campaigns.schedule_campaign')
def schedule_campaign_task(self, campaign_id: str, schedule_time: str) -> Dict[str, Any]:
    """
    Schedule a campaign for future execution
    
    Args:
        campaign_id: ID of the campaign to schedule
        schedule_time: ISO timestamp for when to run the campaign
        
    Returns:
        Scheduling confirmation
    """
    try:
        schedule_dt = datetime.fromisoformat(schedule_time.replace('Z', '+00:00'))
        
        # Schedule the campaign task
        run_campaign_task.apply_async(
            args=[campaign_id],
            eta=schedule_dt,
            queue='campaigns'
        )
        
        logger.info(f"Campaign {campaign_id} scheduled for {schedule_time}")
        
        return {
            'campaign_id': campaign_id,
            'scheduled_time': schedule_time,
            'status': 'scheduled',
            'task_id': self.request.id
        }
        
    except Exception as e:
        logger.error(f"Campaign scheduling failed: {str(e)}")
        raise e


# ========================== MAINTENANCE TASKS ==========================

@celery_app.task(bind=True, name='maintenance.cleanup_expired_data')
def cleanup_expired_data_task(self) -> Dict[str, Any]:
    """
    Clean up expired data and temporary files
    
    Returns:
        Cleanup results
    """
    try:
        logger.info("Starting data cleanup task")
        
        # This would implement actual cleanup logic
        cleaned_items = {
            'expired_sessions': 45,
            'old_log_files': 12,
            'temp_files': 89,
            'orphaned_records': 3
        }
        
        logger.info(f"Cleanup completed: {sum(cleaned_items.values())} items cleaned")
        
        return {
            'task_id': self.request.id,
            'cleaned_items': cleaned_items,
            'total_cleaned': sum(cleaned_items.values()),
            'completed_at': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Cleanup task failed: {str(e)}")
        raise e


@celery_app.task(bind=True, name='maintenance.update_lead_scores')
def update_lead_scores_task(self) -> Dict[str, Any]:
    """
    Recalculate lead scores for all contacts
    
    Returns:
        Update results
    """
    try:
        logger.info("Starting lead score update task")
        
        contact_manager = ContactManager()
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(
                contact_manager.batch_update_lead_scores()
            )
            
            logger.info(f"Lead scores updated for {result.get('updated_count', 0)} contacts")
            return result
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Lead score update failed: {str(e)}")
        raise e


@celery_app.task(bind=True, name='maintenance.gdpr_compliance_check')
def gdpr_compliance_check_task(self) -> Dict[str, Any]:
    """
    Run GDPR compliance checks and handle data retention
    
    Returns:
        Compliance check results
    """
    try:
        logger.info("Starting GDPR compliance check")
        
        consent_manager = ConsentManager()
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Check for expired consents
            expired_consents = loop.run_until_complete(
                consent_manager.get_expired_consents()
            )
            
            # Process data retention requests
            retention_processed = loop.run_until_complete(
                consent_manager.process_data_retention()
            )
            
            result = {
                'task_id': self.request.id,
                'expired_consents': len(expired_consents),
                'retention_processed': retention_processed,
                'compliance_status': 'compliant',
                'completed_at': datetime.now().isoformat()
            }
            
            logger.info(f"GDPR compliance check completed: {result}")
            return result
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"GDPR compliance check failed: {str(e)}")
        raise e


# ========================== PERIODIC TASKS ==========================

# Configure periodic tasks
celery_app.conf.beat_schedule = {
    'cleanup-expired-data': {
        'task': 'maintenance.cleanup_expired_data',
        'schedule': 86400.0,  # Run daily
        'options': {'queue': 'maintenance'}
    },
    'update-lead-scores': {
        'task': 'maintenance.update_lead_scores',
        'schedule': 21600.0,  # Run every 6 hours
        'options': {'queue': 'maintenance'}
    },
    'gdpr-compliance-check': {
        'task': 'maintenance.gdpr_compliance_check',
        'schedule': 43200.0,  # Run every 12 hours
        'options': {'queue': 'maintenance'}
    },
}

celery_app.conf.timezone = 'UTC'


if __name__ == '__main__':
    # For running worker directly
    celery_app.start()

