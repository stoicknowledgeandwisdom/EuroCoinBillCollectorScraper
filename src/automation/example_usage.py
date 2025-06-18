"""
Campaign Engine Usage Examples
==============================

This file demonstrates how to integrate and use the Campaign Engine
in your EuroCoinBillCollector CRM application.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict

from .campaign_engine import (
    CampaignEngine, CampaignConfig, CampaignType, FollowUpStage,
    create_campaign_engine
)
from .celery_config import create_celery_app
from ..crm.models import CommunicationChannel, ConsentScope
from ..messaging.base_gateway import BaseGateway


async def setup_campaign_engine_example():
    """
    Example: Setting up the campaign engine with messaging gateways
    """
    
    # 1. Create Celery app for task processing
    celery_app = create_celery_app('euro_collector_campaigns')
    
    # 2. Setup messaging gateways (you would import your actual gateway implementations)
    messaging_gateways: Dict[CommunicationChannel, BaseGateway] = {
        # CommunicationChannel.EMAIL: YourEmailGateway(config),
        # CommunicationChannel.FACEBOOK: YourFacebookGateway(config),
        # etc.
    }
    
    # 3. Create campaign engine
    engine = create_campaign_engine(
        celery_app=celery_app,
        messaging_gateways=messaging_gateways,
        templates_dir="data/templates"
    )
    
    # 4. Start the engine (this starts the scheduler)
    await engine.start()
    
    return engine


async def create_custom_campaign_example(engine: CampaignEngine):
    """
    Example: Creating a custom campaign configuration
    """
    
    # Define a custom promotional campaign
    promo_config = CampaignConfig(
        name="summer_special_2024",
        campaign_type=CampaignType.PROMOTIONAL,
        channels=[CommunicationChannel.EMAIL, CommunicationChannel.FACEBOOK],
        locales=["en", "de", "fr", "es", "it"],
        target_tags=["commemorative", "euro_coins", "high_value"],
        target_countries=["DE", "FR", "IT", "ES", "NL"],
        min_lead_score=50,  # Target engaged collectors
        max_lead_score=100,
        consent_scopes=[ConsentScope.MARKETING],
        follow_up_enabled=True,
        follow_up_stages=[
            FollowUpStage.D_MINUS_3,
            FollowUpStage.D_MINUS_7
        ],
        personalization_vars={
            "promotion_name": "Summer Commemorative Sale",
            "discount_percent": 15,
            "special_offer": "Free shipping on orders over €100"
        },
        schedule_cron="0 9 * * FRI",  # Every Friday at 9 AM
        max_sends_per_day=500,
        cooldown_days=14  # Don't resend for 2 weeks
    )
    
    # Register the campaign
    engine.register_campaign(promo_config)
    
    print(f"Registered campaign: {promo_config.name}")


async def execute_campaign_example(engine: CampaignEngine):
    """
    Example: Manually executing a campaign for specific collectors
    """
    
    # Execute welcome series for new collectors
    target_collector_ids = [1, 2, 3, 4, 5]  # Example collector IDs
    
    scheduled_count = await engine.execute_campaign(
        campaign_name="welcome_series",
        target_collectors=target_collector_ids
    )
    
    print(f"Welcome series scheduled for {scheduled_count} collectors")


async def monitor_campaign_performance_example(engine: CampaignEngine):
    """
    Example: Monitoring campaign performance and statistics
    """
    
    # Get stats for a specific campaign
    stats = engine.get_campaign_stats("welcome_series")
    
    print("Campaign Performance:")
    print(f"Total Executions: {stats.get('total_executions', 0)}")
    print(f"Success Rate: {stats.get('success_rate', 0):.1f}%")
    print(f"Channel Breakdown: {stats.get('channel_breakdown', {})}")
    
    # You could also implement more advanced analytics:
    # - Conversion rates by follow-up stage
    # - A/B testing results
    # - ROI calculations
    # - Channel performance comparisons


async def template_testing_example():
    """
    Example: Testing template rendering outside of campaigns
    """
    from ..crm.models import Collector
    from .campaign_engine import TemplateEngine
    
    # Create a test collector
    test_collector = Collector(
        id=999,
        name="Test Collector",
        country="DE",
        tags=["euro_coins", "commemorative", "high_value"]
    )
    
    # Initialize template engine
    template_engine = TemplateEngine("data/templates")
    
    # Test template rendering
    try:
        rendered = template_engine.render_template(
            channel=CommunicationChannel.EMAIL,
            locale="en",
            campaign_type=CampaignType.WELCOME,
            stage=FollowUpStage.INITIAL,
            collector=test_collector,
            special_offer="20% off your first purchase"
        )
        
        print("Template rendered successfully:")
        print(f"Subject: {rendered['subject']}")
        print(f"Body preview: {rendered['body'][:200]}...")
        
    except FileNotFoundError as e:
        print(f"Template not found: {e}")
    except Exception as e:
        print(f"Template rendering error: {e}")


async def nightly_refresh_example(engine: CampaignEngine):
    """
    Example: Manually triggering the nightly refresh process
    """
    
    print("Starting manual nightly refresh...")
    await engine.nightly_refresh()
    print("Nightly refresh completed")


async def campaign_engine_lifecycle_example():
    """
    Complete example showing the full lifecycle of the campaign engine
    """
    
    print("🚀 Starting Campaign Engine Example")
    
    # 1. Setup
    engine = await setup_campaign_engine_example()
    print("✅ Campaign engine initialized")
    
    # 2. Create custom campaigns
    await create_custom_campaign_example(engine)
    print("✅ Custom campaign registered")
    
    # 3. Test template rendering
    await template_testing_example()
    print("✅ Template testing completed")
    
    # 4. Execute campaigns (in production, this would be automatic)
    await execute_campaign_example(engine)
    print("✅ Campaign execution initiated")
    
    # 5. Monitor performance
    await monitor_campaign_performance_example(engine)
    print("✅ Performance monitoring demonstrated")
    
    # 6. Cleanup
    await engine.stop()
    print("✅ Campaign engine stopped")
    
    print("🎉 Campaign Engine example completed successfully!")


class CampaignAnalytics:
    """
    Example analytics class for campaign performance tracking
    """
    
    def __init__(self, engine: CampaignEngine):
        self.engine = engine
    
    def get_conversion_funnel(self, campaign_name: str) -> Dict:
        """Calculate conversion rates through the follow-up funnel"""
        
        executions = [ex for ex in self.engine.executions if ex.campaign_name == campaign_name]
        
        funnel = {
            FollowUpStage.INITIAL: {"sent": 0, "completed": 0},
            FollowUpStage.D_MINUS_3: {"sent": 0, "completed": 0}, 
            FollowUpStage.D_MINUS_7: {"sent": 0, "completed": 0},
            FollowUpStage.D_MINUS_14: {"sent": 0, "completed": 0},
        }
        
        for execution in executions:
            stage = execution.stage
            if stage in funnel:
                funnel[stage]["sent"] += 1
                if execution.status.value == "completed":
                    funnel[stage]["completed"] += 1
        
        # Calculate conversion rates
        for stage_data in funnel.values():
            total = stage_data["sent"]
            stage_data["conversion_rate"] = (
                (stage_data["completed"] / total * 100) if total > 0 else 0
            )
        
        return funnel
    
    def get_channel_performance(self, days: int = 30) -> Dict:
        """Analyze performance by communication channel"""
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        recent_executions = [
            ex for ex in self.engine.executions 
            if ex.executed_at and ex.executed_at > cutoff_date
        ]
        
        channel_stats = {}
        for execution in recent_executions:
            channel = execution.channel.value
            if channel not in channel_stats:
                channel_stats[channel] = {
                    "total": 0, "completed": 0, "failed": 0,
                    "avg_time_to_complete": 0
                }
            
            channel_stats[channel]["total"] += 1
            if execution.status.value == "completed":
                channel_stats[channel]["completed"] += 1
            elif execution.status.value == "failed":
                channel_stats[channel]["failed"] += 1
        
        # Calculate success rates
        for stats in channel_stats.values():
            total = stats["total"]
            stats["success_rate"] = (stats["completed"] / total * 100) if total > 0 else 0
        
        return channel_stats


# Demo function to run the examples
if __name__ == "__main__":
    # Run the complete example
    asyncio.run(campaign_engine_lifecycle_example())

