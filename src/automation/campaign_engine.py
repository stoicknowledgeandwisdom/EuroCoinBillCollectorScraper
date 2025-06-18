"""
Campaign Engine for EuroCoinBillCollector CRM
=============================================

Comprehensive automation engine that:
- Reads templates from /data/templates/{channel}/{locale}.md
- Generates personalized content using Jinja2
- Pushes send tasks to Celery queues
- Tracks follow-up ladder (D-3, D-7, D-14)
- Manages campaign scheduling and execution
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from enum import Enum
from dataclasses import dataclass, asdict
from pathlib import Path
import logging

from jinja2 import Environment, FileSystemLoader, Template, select_autoescape
from celery import Celery
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from ..crm.models import (
    Collector, Communication, PlatformPref, LeadScore,
    CommunicationChannel, CommunicationStatus, CommunicationDirection,
    ConsentScope
)
from ..crm.database import get_async_session
from ..messaging.base_gateway import BaseGateway, Message, MessageType, MessageResponse

logger = logging.getLogger(__name__)

class CampaignType(str, Enum):
    """Types of automated campaigns"""
    WELCOME = "welcome"
    NURTURE = "nurture"
    FOLLOW_UP = "follow_up"
    REACTIVATION = "reactivation"
    PROMOTIONAL = "promotional"
    EDUCATIONAL = "educational"
    EVENT_TRIGGERED = "event_triggered"

class CampaignStatus(str, Enum):
    """Campaign execution status"""
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"

class FollowUpStage(str, Enum):
    """Follow-up ladder stages"""
    INITIAL = "initial"
    D_MINUS_3 = "d_minus_3"  # 3 days after initial
    D_MINUS_7 = "d_minus_7"  # 7 days after initial
    D_MINUS_14 = "d_minus_14"  # 14 days after initial
    D_MINUS_30 = "d_minus_30"  # 30 days after initial

@dataclass
class CampaignConfig:
    """Configuration for a campaign"""
    name: str
    campaign_type: CampaignType
    channels: List[CommunicationChannel]
    locales: List[str]
    target_tags: Optional[List[str]] = None
    target_countries: Optional[List[str]] = None
    min_lead_score: Optional[int] = None
    max_lead_score: Optional[int] = None
    consent_scopes: List[ConsentScope] = None
    follow_up_enabled: bool = True
    follow_up_stages: List[FollowUpStage] = None
    personalization_vars: Optional[Dict[str, Any]] = None
    schedule_cron: Optional[str] = None
    max_sends_per_day: Optional[int] = None
    cooldown_days: Optional[int] = 7  # Don't resend same campaign type for X days

    def __post_init__(self):
        if self.consent_scopes is None:
            self.consent_scopes = [ConsentScope.MARKETING]
        if self.follow_up_stages is None:
            self.follow_up_stages = [
                FollowUpStage.D_MINUS_3,
                FollowUpStage.D_MINUS_7,
                FollowUpStage.D_MINUS_14
            ]

@dataclass
class CampaignExecution:
    """Track campaign execution for a specific collector"""
    id: Optional[int] = None
    campaign_name: str = ""
    collector_id: int = 0
    channel: CommunicationChannel = CommunicationChannel.EMAIL
    locale: str = "en"
    stage: FollowUpStage = FollowUpStage.INITIAL
    status: CampaignStatus = CampaignStatus.SCHEDULED
    scheduled_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None
    next_follow_up: Optional[datetime] = None
    communication_id: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime = None
    updated_at: datetime = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = datetime.utcnow()

class TemplateEngine:
    """Jinja2 template engine for personalized content generation"""
    
    def __init__(self, templates_dir: str = "data/templates"):
        self.templates_dir = Path(templates_dir)
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=select_autoescape(['html', 'xml']),
            trim_blocks=True,
            lstrip_blocks=True
        )
        self._setup_custom_filters()
    
    def _setup_custom_filters(self):
        """Setup custom Jinja2 filters for personalization"""
        
        def format_name(name: str) -> str:
            """Format collector name for greeting"""
            if not name:
                return "Fellow Collector"
            return name.title() if name.islower() else name
        
        def format_currency(amount: float, currency: str = "EUR") -> str:
            """Format currency amounts"""
            return f"{amount:.2f} {currency}"
        
        def time_ago(date: datetime) -> str:
            """Human-readable time difference"""
            now = datetime.utcnow()
            diff = now - date
            
            if diff.days > 0:
                return f"{diff.days} day{'s' if diff.days != 1 else ''} ago"
            elif diff.seconds > 3600:
                hours = diff.seconds // 3600
                return f"{hours} hour{'s' if hours != 1 else ''} ago"
            elif diff.seconds > 60:
                minutes = diff.seconds // 60
                return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
            else:
                return "just now"
        
        # Register filters
        self.env.filters['format_name'] = format_name
        self.env.filters['format_currency'] = format_currency
        self.env.filters['time_ago'] = time_ago
    
    def get_template_path(self, channel: CommunicationChannel, locale: str, 
                         campaign_type: CampaignType, stage: FollowUpStage = FollowUpStage.INITIAL) -> Path:
        """Get template file path based on channel, locale, campaign type, and stage"""
        if stage == FollowUpStage.INITIAL:
            filename = f"{campaign_type.value}.md"
        else:
            filename = f"{campaign_type.value}_{stage.value}.md"
        
        return self.templates_dir / channel.value / locale / filename
    
    def template_exists(self, channel: CommunicationChannel, locale: str, 
                       campaign_type: CampaignType, stage: FollowUpStage = FollowUpStage.INITIAL) -> bool:
        """Check if template file exists"""
        return self.get_template_path(channel, locale, campaign_type, stage).exists()
    
    def render_template(self, channel: CommunicationChannel, locale: str,
                       campaign_type: CampaignType, stage: FollowUpStage,
                       collector: Collector, **kwargs) -> Dict[str, str]:
        """Render template with collector data and custom variables"""
        
        template_path = self.get_template_path(channel, locale, campaign_type, stage)
        
        if not template_path.exists():
            # Fallback to English if locale not available
            fallback_path = self.get_template_path(channel, "en", campaign_type, stage)
            if not fallback_path.exists():
                raise FileNotFoundError(f"Template not found: {template_path}")
            template_path = fallback_path
            logger.warning(f"Using fallback template: {fallback_path}")
        
        # Load template
        relative_path = template_path.relative_to(self.templates_dir)
        template = self.env.get_template(str(relative_path))
        
        # Prepare template variables
        template_vars = {
            'collector': collector,
            'channel': channel.value,
            'locale': locale,
            'campaign_type': campaign_type.value,
            'stage': stage.value,
            'current_date': datetime.utcnow(),
            **kwargs
        }
        
        # Render template
        rendered = template.render(**template_vars)
        
        # Parse subject and body (assuming format: Subject: ...\n\n<body>)
        lines = rendered.strip().split('\n')
        subject = ""
        body = rendered
        
        if lines and lines[0].startswith('Subject:'):
            subject = lines[0][8:].strip()  # Remove "Subject: "
            body = '\n'.join(lines[2:]).strip()  # Skip subject line and empty line
        
        return {
            'subject': subject,
            'body': body,
            'rendered': rendered
        }

class CampaignEngine:
    """Main campaign engine for automated marketing flows"""
    
    def __init__(self, 
                 celery_app: Celery,
                 messaging_gateways: Dict[CommunicationChannel, BaseGateway],
                 templates_dir: str = "data/templates"):
        self.celery = celery_app
        self.gateways = messaging_gateways
        self.template_engine = TemplateEngine(templates_dir)
        self.scheduler = AsyncIOScheduler()
        self.campaigns: Dict[str, CampaignConfig] = {}
        self.executions: List[CampaignExecution] = []  # In-memory for demo, should use database
        
        # Setup Celery tasks
        self._register_celery_tasks()
        
        # Setup scheduler
        self._setup_scheduler()
    
    def _register_celery_tasks(self):
        """Register Celery tasks for campaign execution"""
        
        @self.celery.task(name='send_campaign_message')
        def send_campaign_message(execution_data: Dict[str, Any]):
            """Celery task to send campaign message"""
            execution = CampaignExecution(**execution_data)
            return asyncio.run(self._execute_campaign_send(execution))
        
        @self.celery.task(name='schedule_follow_up')
        def schedule_follow_up(execution_data: Dict[str, Any], next_stage: str, delay_days: int):
            """Celery task to schedule follow-up message"""
            execution = CampaignExecution(**execution_data)
            next_stage_enum = FollowUpStage(next_stage)
            
            # Schedule next stage
            next_execution = CampaignExecution(
                campaign_name=execution.campaign_name,
                collector_id=execution.collector_id,
                channel=execution.channel,
                locale=execution.locale,
                stage=next_stage_enum,
                scheduled_at=datetime.utcnow() + timedelta(days=delay_days)
            )
            
            # Queue the follow-up task
            send_campaign_message.apply_async(
                args=[asdict(next_execution)],
                eta=next_execution.scheduled_at
            )
            
            return f"Follow-up scheduled for {next_stage} in {delay_days} days"
    
    def _setup_scheduler(self):
        """Setup APScheduler for recurring campaigns"""
        
        # Nightly refresh job
        self.scheduler.add_job(
            self.nightly_refresh,
            trigger=CronTrigger(hour=2, minute=0),  # 2 AM daily
            id='nightly_refresh',
            name='Nightly Lead Refresh & Campaign Scheduling',
            replace_existing=True
        )
    
    async def start(self):
        """Start the campaign engine"""
        logger.info("Starting Campaign Engine...")
        self.scheduler.start()
        logger.info("Campaign Engine started successfully")
    
    async def stop(self):
        """Stop the campaign engine"""
        logger.info("Stopping Campaign Engine...")
        self.scheduler.shutdown()
        logger.info("Campaign Engine stopped")
    
    def register_campaign(self, config: CampaignConfig):
        """Register a new campaign configuration"""
        self.campaigns[config.name] = config
        
        # If campaign has schedule, add to scheduler
        if config.schedule_cron:
            self.scheduler.add_job(
                self.execute_campaign,
                trigger=CronTrigger.from_crontab(config.schedule_cron),
                args=[config.name],
                id=f'campaign_{config.name}',
                name=f'Campaign: {config.name}',
                replace_existing=True
            )
        
        logger.info(f"Registered campaign: {config.name}")
    
    async def execute_campaign(self, campaign_name: str, target_collectors: Optional[List[int]] = None):
        """Execute a campaign for eligible collectors"""
        
        if campaign_name not in self.campaigns:
            raise ValueError(f"Campaign not found: {campaign_name}")
        
        config = self.campaigns[campaign_name]
        logger.info(f"Executing campaign: {campaign_name}")
        
        # Get eligible collectors
        async with get_async_session() as session:
            collectors = await self._get_eligible_collectors(session, config, target_collectors)
        
        total_scheduled = 0
        
        for collector in collectors:
            # Determine best channel and locale for collector
            channel, locale = await self._determine_best_channel_locale(collector, config)
            
            if channel is None:
                logger.warning(f"No suitable channel found for collector {collector.id}")
                continue
            
            # Create campaign execution
            execution = CampaignExecution(
                campaign_name=campaign_name,
                collector_id=collector.id,
                channel=channel,
                locale=locale,
                stage=FollowUpStage.INITIAL,
                scheduled_at=datetime.utcnow()
            )
            
            # Queue the send task
            self.celery.send_task(
                'send_campaign_message',
                args=[asdict(execution)],
                queue=f'campaign_{channel.value}'
            )
            
            total_scheduled += 1
        
        logger.info(f"Campaign {campaign_name} scheduled for {total_scheduled} collectors")
        return total_scheduled
    
    async def _get_eligible_collectors(self, 
                                     session: AsyncSession,
                                     config: CampaignConfig,
                                     target_collectors: Optional[List[int]] = None) -> List[Collector]:
        """Get collectors eligible for the campaign"""
        
        query = select(Collector)
        
        # Apply filters
        conditions = []
        
        if target_collectors:
            conditions.append(Collector.id.in_(target_collectors))
        
        if config.target_countries:
            conditions.append(Collector.country.in_(config.target_countries))
        
        if config.target_tags:
            # Collectors must have at least one of the target tags
            for tag in config.target_tags:
                conditions.append(Collector.tags.contains([tag]))
        
        # Lead score filtering
        if config.min_lead_score is not None or config.max_lead_score is not None:
            lead_score_query = select(LeadScore.collector_id)
            
            if config.min_lead_score is not None:
                lead_score_query = lead_score_query.where(LeadScore.score >= config.min_lead_score)
            
            if config.max_lead_score is not None:
                lead_score_query = lead_score_query.where(LeadScore.score <= config.max_lead_score)
            
            conditions.append(Collector.id.in_(lead_score_query))
        
        # Apply consent filtering
        if config.consent_scopes:
            pref_query = select(PlatformPref.collector_id).where(
                and_(
                    PlatformPref.channel.in_(config.channels),
                    PlatformPref.consent_scope.in_(config.consent_scopes),
                    PlatformPref.is_active == True
                )
            )
            conditions.append(Collector.id.in_(pref_query))
        
        # Apply cooldown (don't resend same campaign type too soon)
        if config.cooldown_days:
            cooldown_date = datetime.utcnow() - timedelta(days=config.cooldown_days)
            recent_campaigns = [
                ex.collector_id for ex in self.executions
                if ex.campaign_name == config.name and ex.executed_at and ex.executed_at > cooldown_date
            ]
            if recent_campaigns:
                conditions.append(~Collector.id.in_(recent_campaigns))
        
        if conditions:
            query = query.where(and_(*conditions))
        
        result = await session.execute(query)
        return result.scalars().all()
    
    async def _determine_best_channel_locale(self, collector: Collector, config: CampaignConfig) -> tuple[Optional[CommunicationChannel], str]:
        """Determine best communication channel and locale for collector"""
        
        # Get collector's platform preferences
        async with get_async_session() as session:
            prefs_query = select(PlatformPref).where(
                and_(
                    PlatformPref.collector_id == collector.id,
                    PlatformPref.channel.in_(config.channels),
                    PlatformPref.is_active == True
                )
            ).order_by(PlatformPref.is_primary.desc(), PlatformPref.is_verified.desc())
            
            result = await session.execute(prefs_query)
            prefs = result.scalars().all()
        
        if not prefs:
            return None, "en"
        
        # Use primary/verified preference
        best_pref = prefs[0]
        channel = best_pref.channel
        
        # Determine locale (default to country-based locale or English)
        locale = "en"  # Default
        if collector.country:
            country_locale_map = {
                "DE": "de", "FR": "fr", "ES": "es", "IT": "it",
                "NL": "nl", "PT": "pt", "GR": "el", "FI": "fi"
            }
            locale = country_locale_map.get(collector.country, "en")
        
        # Ensure locale is supported
        if locale not in config.locales:
            locale = "en" if "en" in config.locales else config.locales[0]
        
        return channel, locale
    
    async def _execute_campaign_send(self, execution: CampaignExecution) -> Dict[str, Any]:
        """Execute the actual sending of a campaign message"""
        
        try:
            # Get collector data
            async with get_async_session() as session:
                collector_query = select(Collector).where(Collector.id == execution.collector_id)
                result = await session.execute(collector_query)
                collector = result.scalar_one_or_none()
                
                if not collector:
                    raise ValueError(f"Collector not found: {execution.collector_id}")
            
            # Get campaign config
            config = self.campaigns.get(execution.campaign_name)
            if not config:
                raise ValueError(f"Campaign config not found: {execution.campaign_name}")
            
            # Render template
            rendered = self.template_engine.render_template(
                execution.channel,
                execution.locale,
                config.campaign_type,
                execution.stage,
                collector,
                **(config.personalization_vars or {})
            )
            
            # Get gateway for channel
            gateway = self.gateways.get(execution.channel)
            if not gateway:
                raise ValueError(f"Gateway not found for channel: {execution.channel}")
            
            # Get recipient handle
            async with get_async_session() as session:
                pref_query = select(PlatformPref).where(
                    and_(
                        PlatformPref.collector_id == collector.id,
                        PlatformPref.channel == execution.channel,
                        PlatformPref.is_active == True
                    )
                ).order_by(PlatformPref.is_primary.desc())
                
                result = await session.execute(pref_query)
                pref = result.scalar_one_or_none()
                
                if not pref:
                    raise ValueError(f"No active preference found for collector {collector.id} on {execution.channel}")
            
            # Create message
            message = Message(
                content=rendered['body'],
                message_type=MessageType.TEXT,
                recipient=pref.handle,
                subject=rendered['subject'] if rendered['subject'] else None
            )
            
            # Send message
            response = await gateway.send_message(message)
            
            # Update execution status
            execution.status = CampaignStatus.COMPLETED if response.success else CampaignStatus.FAILED
            execution.executed_at = datetime.utcnow()
            execution.updated_at = datetime.utcnow()
            
            # Create communication record
            if response.success:
                async with get_async_session() as session:
                    communication = Communication(
                        collector_id=collector.id,
                        channel=execution.channel,
                        direction=CommunicationDirection.OUTBOUND,
                        body=rendered['body'],
                        subject=rendered['subject'],
                        status=CommunicationStatus.SENT,
                        external_id=response.message_id,
                        extra_metadata=json.dumps({
                            'campaign_name': execution.campaign_name,
                            'campaign_type': config.campaign_type.value,
                            'stage': execution.stage.value,
                            'locale': execution.locale
                        })
                    )
                    session.add(communication)
                    await session.commit()
                    await session.refresh(communication)
                    
                    execution.communication_id = communication.id
                
                # Schedule follow-up if enabled
                if config.follow_up_enabled and execution.stage in config.follow_up_stages:
                    await self._schedule_next_follow_up(execution, config)
            
            # Store execution (in production, this would be in database)
            self.executions.append(execution)
            
            return {
                'success': response.success,
                'execution_id': execution.id,
                'message_id': response.message_id,
                'error': response.error
            }
            
        except Exception as e:
            logger.error(f"Campaign execution failed: {str(e)}")
            execution.status = CampaignStatus.FAILED
            execution.updated_at = datetime.utcnow()
            execution.metadata = {'error': str(e)}
            
            return {
                'success': False,
                'execution_id': execution.id,
                'error': str(e)
            }
    
    async def _schedule_next_follow_up(self, execution: CampaignExecution, config: CampaignConfig):
        """Schedule the next follow-up in the ladder"""
        
        # Determine next stage and delay
        stage_delays = {
            FollowUpStage.INITIAL: (FollowUpStage.D_MINUS_3, 3),
            FollowUpStage.D_MINUS_3: (FollowUpStage.D_MINUS_7, 4),  # 7 days total
            FollowUpStage.D_MINUS_7: (FollowUpStage.D_MINUS_14, 7), # 14 days total
            FollowUpStage.D_MINUS_14: (FollowUpStage.D_MINUS_30, 16), # 30 days total
        }
        
        if execution.stage not in stage_delays:
            return  # No more follow-ups
        
        next_stage, delay_days = stage_delays[execution.stage]
        
        # Check if next stage is enabled
        if next_stage not in config.follow_up_stages:
            return
        
        # Schedule follow-up task
        self.celery.send_task(
            'schedule_follow_up',
            args=[asdict(execution), next_stage.value, delay_days],
            countdown=delay_days * 24 * 60 * 60  # Convert days to seconds
        )
        
        logger.info(f"Scheduled follow-up {next_stage.value} for collector {execution.collector_id} in {delay_days} days")
    
    async def nightly_refresh(self):
        """Nightly job to compute new leads and schedule flows"""
        logger.info("Starting nightly refresh...")
        
        try:
            # Recompute lead scores (simplified example)
            await self._recompute_lead_scores()
            
            # Auto-schedule campaigns based on lead scores
            await self._auto_schedule_campaigns()
            
            # Clean up old executions
            await self._cleanup_old_executions()
            
            logger.info("Nightly refresh completed successfully")
            
        except Exception as e:
            logger.error(f"Nightly refresh failed: {str(e)}")
    
    async def _recompute_lead_scores(self):
        """Recompute lead scores for all collectors"""
        logger.info("Recomputing lead scores...")
        
        async with get_async_session() as session:
            # Get all collectors
            collectors_query = select(Collector)
            result = await session.execute(collectors_query)
            collectors = result.scalars().all()
            
            for collector in collectors:
                # Simple scoring algorithm (can be enhanced)
                score = await self._calculate_lead_score(session, collector)
                
                # Update or create lead score
                existing_score_query = select(LeadScore).where(LeadScore.collector_id == collector.id)
                existing_result = await session.execute(existing_score_query)
                existing_score = existing_result.scalar_one_or_none()
                
                if existing_score:
                    existing_score.score = score
                    existing_score.last_updated = datetime.utcnow()
                    existing_score.updated_at = datetime.utcnow()
                else:
                    new_score = LeadScore(
                        collector_id=collector.id,
                        score=score,
                        calculation_method="nightly_refresh_v1"
                    )
                    session.add(new_score)
            
            await session.commit()
        
        logger.info("Lead scores recomputed")
    
    async def _calculate_lead_score(self, session: AsyncSession, collector: Collector) -> int:
        """Calculate lead score for a collector"""
        
        # Get communication history
        comm_query = select(Communication).where(Communication.collector_id == collector.id)
        comm_result = await session.execute(comm_query)
        communications = comm_result.scalars().all()
        
        # Base score
        score = 50
        
        # Engagement scoring
        outbound_count = sum(1 for c in communications if c.direction == CommunicationDirection.OUTBOUND)
        inbound_count = sum(1 for c in communications if c.direction == CommunicationDirection.INBOUND)
        
        # Boost score for engagement
        score += min(inbound_count * 10, 30)  # Max 30 points for responses
        
        # Recency boost
        recent_comms = [c for c in communications if c.ts > datetime.utcnow() - timedelta(days=30)]
        if recent_comms:
            score += 10
        
        # Tag-based scoring
        valuable_tags = ["euro_coins", "commemorative", "high_value", "rare"]
        matching_tags = set(collector.tags) & set(valuable_tags)
        score += len(matching_tags) * 5
        
        # Ensure score is within bounds
        return max(0, min(100, score))
    
    async def _auto_schedule_campaigns(self):
        """Auto-schedule campaigns based on lead scores and other criteria"""
        logger.info("Auto-scheduling campaigns...")
        
        # Example: Schedule nurture campaigns for medium-score leads
        nurture_config = CampaignConfig(
            name="auto_nurture_medium_leads",
            campaign_type=CampaignType.NURTURE,
            channels=[CommunicationChannel.EMAIL],
            locales=["en", "de", "fr"],
            min_lead_score=40,
            max_lead_score=70,
            consent_scopes=[ConsentScope.MARKETING]
        )
        
        if "auto_nurture_medium_leads" not in self.campaigns:
            self.register_campaign(nurture_config)
        
        # Execute the auto-campaign
        await self.execute_campaign("auto_nurture_medium_leads")
    
    async def _cleanup_old_executions(self):
        """Clean up old campaign executions to prevent memory bloat"""
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        
        original_count = len(self.executions)
        self.executions = [
            ex for ex in self.executions
            if ex.created_at > cutoff_date
        ]
        
        cleaned_count = original_count - len(self.executions)
        if cleaned_count > 0:
            logger.info(f"Cleaned up {cleaned_count} old campaign executions")
    
    def get_campaign_stats(self, campaign_name: str) -> Dict[str, Any]:
        """Get statistics for a campaign"""
        
        executions = [ex for ex in self.executions if ex.campaign_name == campaign_name]
        
        if not executions:
            return {"error": "No executions found for campaign"}
        
        total = len(executions)
        completed = len([ex for ex in executions if ex.status == CampaignStatus.COMPLETED])
        failed = len([ex for ex in executions if ex.status == CampaignStatus.FAILED])
        
        # Channel breakdown
        channel_stats = {}
        for ex in executions:
            channel = ex.channel.value
            if channel not in channel_stats:
                channel_stats[channel] = {"total": 0, "completed": 0, "failed": 0}
            
            channel_stats[channel]["total"] += 1
            if ex.status == CampaignStatus.COMPLETED:
                channel_stats[channel]["completed"] += 1
            elif ex.status == CampaignStatus.FAILED:
                channel_stats[channel]["failed"] += 1
        
        return {
            "campaign_name": campaign_name,
            "total_executions": total,
            "completed": completed,
            "failed": failed,
            "success_rate": (completed / total * 100) if total > 0 else 0,
            "channel_breakdown": channel_stats,
            "last_execution": max((ex.executed_at for ex in executions if ex.executed_at), default=None)
        }

# Factory function for creating campaign engine
def create_campaign_engine(celery_app: Celery, 
                         messaging_gateways: Dict[CommunicationChannel, BaseGateway],
                         templates_dir: str = "data/templates") -> CampaignEngine:
    """Create and configure campaign engine"""
    
    engine = CampaignEngine(celery_app, messaging_gateways, templates_dir)
    
    # Register default campaigns
    default_campaigns = [
        CampaignConfig(
            name="welcome_series",
            campaign_type=CampaignType.WELCOME,
            channels=[CommunicationChannel.EMAIL],
            locales=["en", "de", "fr", "es", "it"],
            consent_scopes=[ConsentScope.TRANSACTIONAL, ConsentScope.MARKETING],
            follow_up_enabled=True
        ),
        CampaignConfig(
            name="nurture_euro_collectors",
            campaign_type=CampaignType.NURTURE,
            channels=[CommunicationChannel.EMAIL, CommunicationChannel.FACEBOOK],
            locales=["en", "de", "fr"],
            target_tags=["euro_coins", "commemorative"],
            min_lead_score=30,
            consent_scopes=[ConsentScope.MARKETING],
            schedule_cron="0 10 * * MON"  # Every Monday at 10 AM
        ),
        CampaignConfig(
            name="reactivation_dormant",
            campaign_type=CampaignType.REACTIVATION,
            channels=[CommunicationChannel.EMAIL],
            locales=["en", "de"],
            max_lead_score=40,
            cooldown_days=30,
            follow_up_enabled=True,
            schedule_cron="0 14 1 * *"  # First day of month at 2 PM
        )
    ]
    
    for config in default_campaigns:
        engine.register_campaign(config)
    
    return engine

