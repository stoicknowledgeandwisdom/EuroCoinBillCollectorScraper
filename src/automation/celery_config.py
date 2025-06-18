"""
Celery Configuration for Campaign Automation
===========================================

Configures Celery workers and queues for campaign message processing.
"""

from celery import Celery
from kombu import Queue
import os

# Celery configuration
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')

def create_celery_app(app_name: str = 'euro_collector_automation') -> Celery:
    """Create and configure Celery application for campaign automation"""
    
    celery_app = Celery(app_name)
    
    # Basic configuration
    celery_app.conf.update(
        broker_url=CELERY_BROKER_URL,
        result_backend=CELERY_RESULT_BACKEND,
        task_serializer='json',
        accept_content=['json'],
        result_serializer='json',
        timezone='UTC',
        enable_utc=True,
        task_track_started=True,
        task_time_limit=300,  # 5 minutes max per task
        task_soft_time_limit=240,  # 4 minutes soft limit
        worker_prefetch_multiplier=1,
        task_acks_late=True,
        worker_disable_rate_limits=False,
        task_routes={
            # Route campaign tasks to specific queues based on channel
            'send_campaign_message': {'queue': 'campaigns'},
            'schedule_follow_up': {'queue': 'campaigns'},
            'automation.campaign_engine.send_campaign_message': {'queue': 'campaigns'},
            'automation.campaign_engine.schedule_follow_up': {'queue': 'campaigns'},
        }
    )
    
    # Define queues for different communication channels
    celery_app.conf.task_routes.update({
        # Email campaigns go to email queue (can be processed on dedicated workers)
        'campaign_email': {'queue': 'campaign_email'},
        # Social media campaigns (Facebook, Instagram) to social queue  
        'campaign_facebook': {'queue': 'campaign_social'},
        'campaign_instagram': {'queue': 'campaign_social'},
        # High-priority channels
        'campaign_whatsapp': {'queue': 'campaign_priority'},
        'campaign_sms': {'queue': 'campaign_priority'},
    })
    
    # Define the actual queues with routing keys
    celery_app.conf.task_queues = (
        # Default campaign queue
        Queue('campaigns', routing_key='campaigns'),
        
        # Channel-specific queues for better resource management
        Queue('campaign_email', routing_key='campaign.email'),
        Queue('campaign_social', routing_key='campaign.social'), 
        Queue('campaign_priority', routing_key='campaign.priority'),
        
        # Utility queues
        Queue('campaign_analytics', routing_key='campaign.analytics'),
        Queue('campaign_cleanup', routing_key='campaign.cleanup'),
    )
    
    # Rate limiting for different channels
    celery_app.conf.task_annotations = {
        'send_campaign_message': {
            'rate_limit': '100/m',  # 100 messages per minute default
        },
        'campaign_email': {
            'rate_limit': '200/m',  # Email can handle higher throughput
        },
        'campaign_facebook': {
            'rate_limit': '50/m',   # Social media more conservative
        },
        'campaign_whatsapp': {
            'rate_limit': '30/m',   # WhatsApp has strict limits
        },
        'campaign_sms': {
            'rate_limit': '20/m',   # SMS even more conservative
        }
    }
    
    # Beat schedule for recurring tasks
    celery_app.conf.beat_schedule = {
        'nightly-lead-refresh': {
            'task': 'automation.campaign_engine.nightly_refresh',
            'schedule': 30.0,  # Every 30 seconds for demo - should be daily
            'options': {'queue': 'campaigns'}
        },
        'campaign-analytics-hourly': {
            'task': 'automation.analytics.generate_hourly_stats', 
            'schedule': 3600.0,  # Every hour
            'options': {'queue': 'campaign_analytics'}
        },
        'cleanup-old-tasks': {
            'task': 'automation.cleanup.clean_old_executions',
            'schedule': 86400.0,  # Daily
            'options': {'queue': 'campaign_cleanup'}
        }
    }
    
    return celery_app

# Create default app instance
celery_app = create_celery_app()

# Autodiscover tasks from campaign engine
celery_app.autodiscover_tasks(['src.automation'])

if __name__ == '__main__':
    celery_app.start()

