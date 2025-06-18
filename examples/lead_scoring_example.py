#!/usr/bin/env python3
"""
Lead Scoring System Example
===========================

This example demonstrates how to use the lead scoring system to:
1. Score individual collectors
2. Batch score all collectors
3. Handle webhook notifications
4. Analyze scoring factors

Run this script after setting up the database and adding some test data.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Optional

# Configure logging to see scoring details
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Import the lead scoring system
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.crm.lead_scoring import (
    LeadScoringEngine, 
    score_collector_by_id, 
    batch_score_collectors
)
from src.crm.models import Collector, Communication, LeadScore, PlatformPref, CommunicationChannel, CommunicationDirection
from src.crm.database import get_db_session


async def example_score_single_collector():
    """Example: Score a single collector"""
    print("\n=== Scoring Single Collector ===")
    
    # Score collector ID 1 (adjust as needed for your test data)
    collector_id = 1
    webhook_url = "https://httpbin.org/post"  # Test webhook endpoint
    
    try:
        result = await score_collector_by_id(collector_id, webhook_url)
        
        if result:
            print(f"✅ Collector {collector_id} scored successfully!")
            print(f"   Score: {result.score}/100")
            print(f"   Method: {result.calculation_method}")
            print(f"   Last Updated: {result.last_updated}")
            
            # Parse and display scoring factors
            if result.factors_json:
                factors = json.loads(result.factors_json)
                print("   Scoring Breakdown:")
                for factor, value in factors.items():
                    if isinstance(value, float):
                        print(f"     {factor}: {value:.2f}")
                    else:
                        print(f"     {factor}: {value}")
        else:
            print(f"❌ Failed to score collector {collector_id}")
            
    except Exception as e:
        print(f"❌ Error scoring collector: {e}")


async def example_batch_scoring():
    """Example: Score all collectors in batch"""
    print("\n=== Batch Scoring All Collectors ===")
    
    webhook_url = "https://httpbin.org/post"  # Test webhook endpoint
    
    try:
        await batch_score_collectors(webhook_url)
        print("✅ Batch scoring completed successfully!")
        
    except Exception as e:
        print(f"❌ Error in batch scoring: {e}")


async def example_custom_scoring_engine():
    """Example: Using the scoring engine directly for more control"""
    print("\n=== Custom Scoring Engine Usage ===")
    
    # Initialize engine
    engine = LeadScoringEngine()
    engine.hot_lead_threshold = 80  # Custom hot lead threshold
    await engine.initialize(webhook_url="https://httpbin.org/post")
    
    # Score multiple collectors with custom session handling
    with next(get_db_session()) as session:
        # Get first 3 collectors for example
        collectors = session.exec(
            "SELECT id FROM collectors LIMIT 3"
        ).fetchall()
        
        results = []
        for collector_row in collectors:
            collector_id = collector_row[0]
            
            try:
                result = await engine.score_collector(collector_id, session)
                if result:
                    results.append((collector_id, result.score))
                    print(f"   Collector {collector_id}: {result.score}/100")
                    
            except Exception as e:
                print(f"   ❌ Error scoring collector {collector_id}: {e}")
        
        # Show summary
        if results:
            avg_score = sum(score for _, score in results) / len(results)
            hot_leads = [cid for cid, score in results if score >= engine.hot_lead_threshold]
            
            print(f"\n   📊 Summary:")
            print(f"   - Collectors scored: {len(results)}")
            print(f"   - Average score: {avg_score:.1f}")
            print(f"   - Hot leads (≥{engine.hot_lead_threshold}): {len(hot_leads)}")
            if hot_leads:
                print(f"   - Hot lead IDs: {hot_leads}")


def example_analyze_scoring_factors():
    """Example: Analyze detailed scoring factors from database"""
    print("\n=== Analyzing Scoring Factors ===")
    
    try:
        with next(get_db_session()) as session:
            # Get top 5 scored collectors
            top_scores = session.exec(
                "SELECT collector_id, score, factors_json FROM lead_scores "
                "ORDER BY score DESC LIMIT 5"
            ).fetchall()
            
            if not top_scores:
                print("   No lead scores found in database")
                return
            
            print("   Top 5 Collectors by Score:")
            print("   " + "="*50)
            
            for collector_id, score, factors_json in top_scores:
                print(f"\n   Collector {collector_id} - Score: {score}/100")
                
                if factors_json:
                    try:
                        factors = json.loads(factors_json)
                        
                        # Show key factors
                        print(f"     Sentiment: {factors.get('sentiment_score', 0):.2f}")
                        print(f"     Engagement: {factors.get('engagement_score', 0):.2f}")
                        print(f"     Recency: {factors.get('recency_score', 0):.2f}")
                        print(f"     Quality: {factors.get('quality_score', 0):.2f}")
                        print(f"     Domain Authority: {factors.get('domain_authority_score', 0):.2f}")
                        print(f"     Channel Weight: {factors.get('channel_weight', 1):.2f}")
                        
                    except json.JSONDecodeError:
                        print("     (Unable to parse factors)")
                else:
                    print("     (No detailed factors available)")
                    
    except Exception as e:
        print(f"   ❌ Error analyzing factors: {e}")


async def example_create_test_data():
    """Example: Create some test data for demonstration"""
    print("\n=== Creating Test Data ===")
    
    try:
        with next(get_db_session()) as session:
            # Check if we already have test data
            existing_collector = session.exec(
                "SELECT id FROM collectors WHERE name = 'Test Collector' LIMIT 1"
            ).first()
            
            if existing_collector:
                print("   Test data already exists, skipping creation")
                return existing_collector[0]
            
            # Create a test collector
            collector = Collector(
                name="Test Collector",
                country="US",
                tags=["euro_coins", "high_value"],
                source_url="https://example.com/test"
            )
            session.add(collector)
            session.commit()
            session.refresh(collector)
            
            # Add some platform preferences
            email_pref = PlatformPref(
                collector_id=collector.id,
                channel=CommunicationChannel.EMAIL,
                handle="test@businessdomain.com",
                is_primary=True,
                is_verified=True
            )
            session.add(email_pref)
            
            # Add some communications
            communications = [
                Communication(
                    collector_id=collector.id,
                    channel=CommunicationChannel.EMAIL,
                    direction=CommunicationDirection.OUTBOUND,
                    body="Hello! I see you're interested in euro coin collecting. We have some rare pieces available.",
                    subject="Rare Euro Coins Available",
                    ts=datetime.utcnow() - timedelta(days=2)
                ),
                Communication(
                    collector_id=collector.id,
                    channel=CommunicationChannel.EMAIL,
                    direction=CommunicationDirection.INBOUND,
                    body="Yes, I'm very interested! I collect commemorative euros and am looking for specific years. What do you have available? I have a good budget for quality pieces.",
                    subject="Re: Rare Euro Coins Available",
                    ts=datetime.utcnow() - timedelta(days=2, hours=2)
                ),
                Communication(
                    collector_id=collector.id,
                    channel=CommunicationChannel.EMAIL,
                    direction=CommunicationDirection.OUTBOUND,
                    body="Great! I have 2004 commemorative euros from several countries. Prices range from €50-200 depending on condition.",
                    subject="Re: Rare Euro Coins Available",
                    ts=datetime.utcnow() - timedelta(days=1)
                ),
                Communication(
                    collector_id=collector.id,
                    channel=CommunicationChannel.EMAIL,
                    direction=CommunicationDirection.INBOUND,
                    body="Perfect! Can you send me photos and exact prices? I'm ready to purchase if the quality is good.",
                    subject="Re: Rare Euro Coins Available",
                    ts=datetime.utcnow() - timedelta(hours=6)
                )
            ]
            
            for comm in communications:
                session.add(comm)
            
            session.commit()
            
            print(f"   ✅ Created test collector (ID: {collector.id}) with communications")
            return collector.id
            
    except Exception as e:
        print(f"   ❌ Error creating test data: {e}")
        return None


async def main():
    """Main example function"""
    print("🚀 Lead Scoring System Examples")
    print("=" * 50)
    
    # Create test data if needed
    test_collector_id = await example_create_test_data()
    
    # Run examples
    await example_score_single_collector()
    await example_batch_scoring()
    await example_custom_scoring_engine()
    example_analyze_scoring_factors()
    
    print("\n" + "=" * 50)
    print("✅ All examples completed!")
    print("\nNext steps:")
    print("1. Set up a real webhook endpoint for UI notifications")
    print("2. Schedule regular batch scoring (e.g., hourly cron job)")
    print("3. Monitor scoring performance and adjust thresholds")
    print("4. Integrate with your UI for real-time lead notifications")


if __name__ == "__main__":
    asyncio.run(main())

