#!/usr/bin/env python3
"""
Seed Reference Data

Loads ISO country list and initial collector tags into the database.
This script can be run after database initialization to populate reference tables.
"""

import sys
import os
from typing import List, Dict, Any

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.crm.models import Country, Tag
from src.crm.database import DatabaseManager


# ISO 3166-1 alpha-2 country codes with regions
COUNTRIES_DATA = [
    # Europe
    {"code": "AD", "name": "Andorra", "name_official": "Principality of Andorra", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "AL", "name": "Albania", "name_official": "Republic of Albania", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "AT", "name": "Austria", "name_official": "Republic of Austria", "region": "Europe", "subregion": "Western Europe"},
    {"code": "BA", "name": "Bosnia and Herzegovina", "name_official": "Bosnia and Herzegovina", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "BE", "name": "Belgium", "name_official": "Kingdom of Belgium", "region": "Europe", "subregion": "Western Europe"},
    {"code": "BG", "name": "Bulgaria", "name_official": "Republic of Bulgaria", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "BY", "name": "Belarus", "name_official": "Republic of Belarus", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "CH", "name": "Switzerland", "name_official": "Swiss Confederation", "region": "Europe", "subregion": "Western Europe"},
    {"code": "CY", "name": "Cyprus", "name_official": "Republic of Cyprus", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "CZ", "name": "Czech Republic", "name_official": "Czech Republic", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "DE", "name": "Germany", "name_official": "Federal Republic of Germany", "region": "Europe", "subregion": "Western Europe"},
    {"code": "DK", "name": "Denmark", "name_official": "Kingdom of Denmark", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "EE", "name": "Estonia", "name_official": "Republic of Estonia", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "ES", "name": "Spain", "name_official": "Kingdom of Spain", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "FI", "name": "Finland", "name_official": "Republic of Finland", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "FR", "name": "France", "name_official": "French Republic", "region": "Europe", "subregion": "Western Europe"},
    {"code": "GB", "name": "United Kingdom", "name_official": "United Kingdom of Great Britain and Northern Ireland", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "GR", "name": "Greece", "name_official": "Hellenic Republic", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "HR", "name": "Croatia", "name_official": "Republic of Croatia", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "HU", "name": "Hungary", "name_official": "Hungary", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "IE", "name": "Ireland", "name_official": "Republic of Ireland", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "IS", "name": "Iceland", "name_official": "Republic of Iceland", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "IT", "name": "Italy", "name_official": "Italian Republic", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "LI", "name": "Liechtenstein", "name_official": "Principality of Liechtenstein", "region": "Europe", "subregion": "Western Europe"},
    {"code": "LT", "name": "Lithuania", "name_official": "Republic of Lithuania", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "LU", "name": "Luxembourg", "name_official": "Grand Duchy of Luxembourg", "region": "Europe", "subregion": "Western Europe"},
    {"code": "LV", "name": "Latvia", "name_official": "Republic of Latvia", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "MC", "name": "Monaco", "name_official": "Principality of Monaco", "region": "Europe", "subregion": "Western Europe"},
    {"code": "MD", "name": "Moldova", "name_official": "Republic of Moldova", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "ME", "name": "Montenegro", "name_official": "Montenegro", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "MK", "name": "North Macedonia", "name_official": "Republic of North Macedonia", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "MT", "name": "Malta", "name_official": "Republic of Malta", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "NL", "name": "Netherlands", "name_official": "Kingdom of the Netherlands", "region": "Europe", "subregion": "Western Europe"},
    {"code": "NO", "name": "Norway", "name_official": "Kingdom of Norway", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "PL", "name": "Poland", "name_official": "Republic of Poland", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "PT", "name": "Portugal", "name_official": "Portuguese Republic", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "RO", "name": "Romania", "name_official": "Romania", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "RS", "name": "Serbia", "name_official": "Republic of Serbia", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "RU", "name": "Russia", "name_official": "Russian Federation", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "SE", "name": "Sweden", "name_official": "Kingdom of Sweden", "region": "Europe", "subregion": "Northern Europe"},
    {"code": "SI", "name": "Slovenia", "name_official": "Republic of Slovenia", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "SK", "name": "Slovakia", "name_official": "Slovak Republic", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "SM", "name": "San Marino", "name_official": "Republic of San Marino", "region": "Europe", "subregion": "Southern Europe"},
    {"code": "UA", "name": "Ukraine", "name_official": "Ukraine", "region": "Europe", "subregion": "Eastern Europe"},
    {"code": "VA", "name": "Vatican City", "name_official": "Vatican City State", "region": "Europe", "subregion": "Southern Europe"},
    
    # North America
    {"code": "US", "name": "United States", "name_official": "United States of America", "region": "Americas", "subregion": "Northern America"},
    {"code": "CA", "name": "Canada", "name_official": "Canada", "region": "Americas", "subregion": "Northern America"},
    {"code": "MX", "name": "Mexico", "name_official": "United Mexican States", "region": "Americas", "subregion": "Central America"},
    
    # Asia
    {"code": "JP", "name": "Japan", "name_official": "Japan", "region": "Asia", "subregion": "Eastern Asia"},
    {"code": "CN", "name": "China", "name_official": "People's Republic of China", "region": "Asia", "subregion": "Eastern Asia"},
    {"code": "KR", "name": "South Korea", "name_official": "Republic of Korea", "region": "Asia", "subregion": "Eastern Asia"},
    {"code": "IN", "name": "India", "name_official": "Republic of India", "region": "Asia", "subregion": "Southern Asia"},
    {"code": "SG", "name": "Singapore", "name_official": "Republic of Singapore", "region": "Asia", "subregion": "South-Eastern Asia"},
    {"code": "HK", "name": "Hong Kong", "name_official": "Hong Kong Special Administrative Region", "region": "Asia", "subregion": "Eastern Asia"},
    
    # Oceania
    {"code": "AU", "name": "Australia", "name_official": "Commonwealth of Australia", "region": "Oceania", "subregion": "Australia and New Zealand"},
    {"code": "NZ", "name": "New Zealand", "name_official": "New Zealand", "region": "Oceania", "subregion": "Australia and New Zealand"},
]


# Initial collector tags organized by category
TAGS_DATA = [
    # Currency Type
    {"name": "euro_coins", "category": "currency_type", "description": "Collectors interested in Euro coins"},
    {"name": "euro_banknotes", "category": "currency_type", "description": "Collectors interested in Euro banknotes"},
    {"name": "national_coins", "category": "currency_type", "description": "Collectors interested in pre-Euro national coins"},
    {"name": "national_banknotes", "category": "currency_type", "description": "Collectors interested in pre-Euro national banknotes"},
    {"name": "commemorative_coins", "category": "currency_type", "description": "Collectors interested in commemorative coins"},
    {"name": "proof_coins", "category": "currency_type", "description": "Collectors interested in proof coins"},
    {"name": "uncirculated_coins", "category": "currency_type", "description": "Collectors interested in uncirculated coins"},
    
    # Era/Period
    {"name": "ancient", "category": "era", "description": "Ancient coins and currency"},
    {"name": "medieval", "category": "era", "description": "Medieval period coins"},
    {"name": "modern", "category": "era", "description": "Modern era coins (19th-20th century)"},
    {"name": "contemporary", "category": "era", "description": "Contemporary coins (21st century)"},
    
    # Condition/Grade
    {"name": "mint_condition", "category": "condition", "description": "Mint state/uncirculated condition"},
    {"name": "high_grade", "category": "condition", "description": "High grade coins (XF/AU)"},
    {"name": "circulated", "category": "condition", "description": "Circulated coins acceptable"},
    {"name": "rare_varieties", "category": "condition", "description": "Interested in rare varieties and errors"},
    
    # Value Range
    {"name": "budget_collector", "category": "value_range", "description": "Budget-conscious collector (under €50)"},
    {"name": "mid_range", "category": "value_range", "description": "Mid-range collector (€50-€500)"},
    {"name": "high_value", "category": "value_range", "description": "High-value collector (€500+)"},
    {"name": "investment_grade", "category": "value_range", "description": "Investment-grade pieces"},
    
    # Specializations
    {"name": "error_coins", "category": "specialization", "description": "Error and variety coins"},
    {"name": "first_day_covers", "category": "specialization", "description": "First day covers and numismatic items"},
    {"name": "mint_sets", "category": "specialization", "description": "Official mint sets"},
    {"name": "bi_metallic", "category": "specialization", "description": "Bi-metallic coins"},
    {"name": "silver_coins", "category": "specialization", "description": "Silver content coins"},
    {"name": "gold_coins", "category": "specialization", "description": "Gold content coins"},
    
    # Geographic Focus
    {"name": "eurozone_focus", "category": "geographic", "description": "Focus on Eurozone countries"},
    {"name": "german_states", "category": "geographic", "description": "German states and regions"},
    {"name": "italian_states", "category": "geographic", "description": "Italian states and regions"},
    {"name": "french_regions", "category": "geographic", "description": "French regions and territories"},
    {"name": "nordic_countries", "category": "geographic", "description": "Nordic/Scandinavian countries"},
    {"name": "balkan_region", "category": "geographic", "description": "Balkan region"},
    
    # Behavior/Engagement
    {"name": "active_trader", "category": "behavior", "description": "Actively trades and exchanges"},
    {"name": "forum_participant", "category": "behavior", "description": "Active on numismatic forums"},
    {"name": "auction_bidder", "category": "behavior", "description": "Regular auction participant"},
    {"name": "bulk_buyer", "category": "behavior", "description": "Purchases in bulk/lots"},
    {"name": "quality_focused", "category": "behavior", "description": "Quality over quantity approach"},
    
    # Communication Preferences
    {"name": "email_preferred", "category": "communication", "description": "Prefers email communication"},
    {"name": "forum_only", "category": "communication", "description": "Communicates only via forums"},
    {"name": "multilingual", "category": "communication", "description": "Speaks multiple languages"},
    {"name": "english_speaker", "category": "communication", "description": "English speaker"},
    {"name": "german_speaker", "category": "communication", "description": "German speaker"},
    {"name": "french_speaker", "category": "communication", "description": "French speaker"},
    {"name": "spanish_speaker", "category": "communication", "description": "Spanish speaker"},
    {"name": "italian_speaker", "category": "communication", "description": "Italian speaker"},
]


def seed_countries(db_manager: DatabaseManager) -> int:
    """
    Seed countries table with ISO country data
    
    Args:
        db_manager: Database manager instance
        
    Returns:
        Number of countries inserted
    """
    with next(db_manager.get_session()) as session:
        # Check if countries already exist
        existing_count = session.query(Country).count()
        if existing_count > 0:
            print(f"Countries table already has {existing_count} entries, skipping...")
            return 0
        
        # Insert countries
        countries = [Country(**country_data) for country_data in COUNTRIES_DATA]
        session.add_all(countries)
        session.commit()
        
        print(f"Inserted {len(countries)} countries")
        return len(countries)


def seed_tags(db_manager: DatabaseManager) -> int:
    """
    Seed tags table with initial collector tags
    
    Args:
        db_manager: Database manager instance
        
    Returns:
        Number of tags inserted
    """
    with next(db_manager.get_session()) as session:
        # Check if tags already exist
        existing_count = session.query(Tag).count()
        if existing_count > 0:
            print(f"Tags table already has {existing_count} entries, skipping...")
            return 0
        
        # Insert tags
        tags = [Tag(**tag_data) for tag_data in TAGS_DATA]
        session.add_all(tags)
        session.commit()
        
        print(f"Inserted {len(tags)} tags")
        return len(tags)


def main():
    """Main function to run the seeding process"""
    print("Starting reference data seeding...")
    
    # Initialize database manager
    db_manager = DatabaseManager(echo=True)
    
    try:
        # Seed countries
        countries_count = seed_countries(db_manager)
        
        # Seed tags
        tags_count = seed_tags(db_manager)
        
        print(f"\nSeeding completed successfully!")
        print(f"- Countries: {countries_count}")
        print(f"- Tags: {tags_count}")
        
    except Exception as e:
        print(f"Error during seeding: {e}")
        raise


if __name__ == "__main__":
    main()

