"""
Automation Module for EuroCoinBillCollector CRM
==============================================

This module provides comprehensive automation capabilities including:
- Campaign engine for personalized marketing flows
- Template-based content generation with Jinja2
- Celery task queue integration
- Follow-up ladder automation (D-3, D-7, D-14)
- APScheduler for recurring campaigns and nightly refresh
"""

from .campaign_engine import (
    CampaignEngine,
    CampaignConfig,
    CampaignExecution,
    TemplateEngine,
    CampaignType,
    CampaignStatus,
    FollowUpStage,
    create_campaign_engine
)

__all__ = [
    'CampaignEngine',
    'CampaignConfig', 
    'CampaignExecution',
    'TemplateEngine',
    'CampaignType',
    'CampaignStatus',
    'FollowUpStage',
    'create_campaign_engine'
]

__version__ = '1.0.0'

