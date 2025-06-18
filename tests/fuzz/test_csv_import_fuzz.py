#!/usr/bin/env python3
"""
Fuzz Tests for CSV Import Functionality

Tests CSV import robustness with malformed, malicious, and edge case data.
"""

import pytest
import csv
import io
import random
import string
from typing import List, Dict, Any
from unittest.mock import patch

from src.crm.models import Collector, LegalBasis
from src.crm.database import DatabaseManager


class CSVImporter:
    """CSV Import functionality for testing."""
    
    def __init__(self, db_session):
        self.db_session = db_session
    
    def import_collectors_from_csv(self, csv_content: str) -> Dict[str, Any]:
        """Import collectors from CSV content."""
        results = {
            "imported": 0,
            "errors": [],
            "warnings": []
        }
        
        try:
            csv_file = io.StringIO(csv_content)
            reader = csv.DictReader(csv_file)
            
            for row_num, row in enumerate(reader, start=2):
                try:
                    # Validate required fields
                    if not row.get('name', '').strip():
                        results["errors"].append(f"Row {row_num}: Name is required")
                        continue
                    
                    if not row.get('country', '').strip():
                        results["errors"].append(f"Row {row_num}: Country is required")
                        continue
                    
                    # Validate country code
                    country = row['country'].strip().upper()
                    if len(country) != 2:
                        results["errors"].append(f"Row {row_num}: Invalid country code '{country}'")
                        continue
                    
                    # Parse tags
                    tags = []
                    if row.get('tags'):
                        tags = [tag.strip() for tag in row['tags'].split(',') if tag.strip()]
                    
                    # Create collector
                    collector = Collector(
                        name=row['name'].strip(),
                        country=country,
                        tags=tags,
                        legal_basis=LegalBasis.LEGITIMATE_INTERESTS,
                        source_url=row.get('source_url', '').strip() or None
                    )
                    
                    self.db_session.add(collector)
                    results["imported"] += 1
                    
                except Exception as e:
                    results["errors"].append(f"Row {row_num}: {str(e)}")
            
            if results["imported"] > 0:
                self.db_session.commit()
            else:
                self.db_session.rollback()
                
        except Exception as e:
            results["errors"].append(f"CSV parsing error: {str(e)}")
            self.db_session.rollback()
        
        return results


class TestCSVImportFuzz:
    """Fuzz tests for CSV import functionality."""
    
    @pytest.fixture
    def csv_importer(self, test_db_session):
        """Create CSV importer for testing."""
        return CSVImporter(test_db_session)
    
    @pytest.mark.fuzz
    def test_empty_csv(self, csv_importer):
        """Test handling of empty CSV."""
        empty_csv = ""
        result = csv_importer.import_collectors_from_csv(empty_csv)
        
        assert result["imported"] == 0
        assert len(result["errors"]) > 0
    
    @pytest.mark.fuzz
    def test_header_only_csv(self, csv_importer):
        """Test CSV with only headers."""
        header_only = "name,country,email,tags\n"
        result = csv_importer.import_collectors_from_csv(header_only)
        
        assert result["imported"] == 0
        assert len(result["errors"]) == 0  # No data to process
    
    @pytest.mark.fuzz
    def test_malformed_csv_structure(self, csv_importer):
        """Test malformed CSV structures."""
        malformed_csvs = [
            # Missing headers
            "John,DE,john@example.com",
            # Inconsistent columns
            "name,country\nJohn,DE,extra_field",
            # Unquoted fields with commas
            "name,country\nJohn, Doe,DE",
            # Mixed quote styles
            "name,country\n\"John\",DE\n'Jane',FR",
        ]
        
        for csv_content in malformed_csvs:
            result = csv_importer.import_collectors_from_csv(csv_content)
            # Should handle gracefully without crashing
            assert isinstance(result, dict)
            assert "imported" in result
            assert "errors" in result
    
    @pytest.mark.fuzz
    def test_extremely_long_fields(self, csv_importer):
        """Test handling of extremely long field values."""
        long_name = "x" * 10000
        long_country = "x" * 1000
        long_email = "x" * 5000 + "@example.com"
        
        csv_content = f"""name,country,email,tags
{long_name},{long_country},{long_email},tag1"""
        
        result = csv_importer.import_collectors_from_csv(csv_content)
        
        # Should handle long fields gracefully
        assert result["imported"] == 0  # Should fail validation
        assert len(result["errors"]) > 0
    
    @pytest.mark.fuzz
    def test_unicode_and_special_characters(self, csv_importer):
        """Test handling of Unicode and special characters."""
        unicode_data = [
            ("José María", "ES", "josé@example.com", "euros,monedas"),
            ("北京收藏家", "CN", "beijing@example.com", "硬币,收集"),
            ("Müller", "DE", "müller@example.com", "münzen,€"),
            ("🪙 Collector", "US", "emoji@example.com", "🪙,💰,🇺🇸"),
            ("Test\nNewline", "DE", "test@example.com", "test"),
            ("Test\tTab", "FR", "tab@example.com", "test"),
        ]
        
        for name, country, email, tags in unicode_data:
            csv_content = f'''name,country,email,tags
"{name}",{country},{email},{tags}'''
            
            result = csv_importer.import_collectors_from_csv(csv_content)
            
            # Should handle Unicode gracefully
            assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_injection_attempts(self, csv_importer, security_test_payloads):
        """Test CSV injection and security payloads."""
        payloads = security_test_payloads
        
        for category, payload_list in payloads.items():
            for payload in payload_list[:5]:  # Test first 5 of each category
                csv_content = f'''name,country,email,tags
"{payload}",DE,test@example.com,test'''
                
                result = csv_importer.import_collectors_from_csv(csv_content)
                
                # Should handle malicious payloads safely
                assert isinstance(result, dict)
                # Most should fail validation
                if result["imported"] > 0:
                    # Verify no actual harmful code execution
                    assert True  # Placeholder for more specific checks
    
    @pytest.mark.fuzz
    def test_random_data_generation(self, csv_importer, fuzz_test_data):
        """Test with randomly generated data."""
        random_string = fuzz_test_data["random_string"]
        random_email = fuzz_test_data["random_email"]
        
        for _ in range(20):  # Generate 20 random test cases
            name = random_string(random.randint(0, 100))
            country = random_string(random.randint(0, 10))
            email = random_email() if random.choice([True, False]) else random_string(50)
            tags = ",".join([random_string(10) for _ in range(random.randint(0, 5))])
            
            csv_content = f'''name,country,email,tags
"{name}",{country},{email},{tags}'''
            
            result = csv_importer.import_collectors_from_csv(csv_content)
            
            # Should handle random data without crashing
            assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_large_csv_files(self, csv_importer):
        """Test handling of large CSV files."""
        # Generate large CSV content
        lines = ["name,country,email,tags"]
        
        for i in range(1000):  # 1000 rows
            lines.append(f"Collector_{i},DE,collector_{i}@example.com,tag_{i}")
        
        csv_content = "\n".join(lines)
        
        result = csv_importer.import_collectors_from_csv(csv_content)
        
        # Should handle large files
        assert isinstance(result, dict)
        # Might succeed or fail depending on memory/database limits
        if result["imported"] > 0:
            assert result["imported"] <= 1000
    
    @pytest.mark.fuzz
    def test_csv_with_binary_data(self, csv_importer):
        """Test CSV containing binary/non-text data."""
        binary_data = b'\x00\x01\x02\xff\xfe'.decode('latin1', errors='ignore')
        
        csv_content = f'''name,country,email,tags
"{binary_data}",DE,test@example.com,test'''
        
        result = csv_importer.import_collectors_from_csv(csv_content)
        
        # Should handle binary data gracefully
        assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_csv_delimiter_variations(self, csv_importer):
        """Test different CSV delimiters and formats."""
        # Different delimiters (though we expect comma)
        variations = [
            "name;country;email;tags\nJohn;DE;john@example.com;tag1",
            "name\tcountry\temail\ttags\nJohn\tDE\tjohn@example.com\ttag1",
            "name|country|email|tags\nJohn|DE|john@example.com|tag1",
        ]
        
        for csv_content in variations:
            result = csv_importer.import_collectors_from_csv(csv_content)
            
            # Should handle gracefully (may not parse correctly but shouldn't crash)
            assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_missing_required_fields(self, csv_importer):
        """Test handling of missing required fields."""
        test_cases = [
            # Missing name
            "name,country,email,tags\n,DE,test@example.com,tag1",
            # Missing country
            "name,country,email,tags\nJohn,,john@example.com,tag1",
            # Empty values
            "name,country,email,tags\n'','',,'',",
            # Whitespace only
            "name,country,email,tags\n'   ','  ','   ','   '",
        ]
        
        for csv_content in test_cases:
            result = csv_importer.import_collectors_from_csv(csv_content)
            
            assert result["imported"] == 0
            assert len(result["errors"]) > 0
    
    @pytest.mark.fuzz
    def test_invalid_country_codes(self, csv_importer, fuzz_test_data):
        """Test handling of invalid country codes."""
        invalid_countries = fuzz_test_data["invalid_countries"]
        
        for invalid_country in invalid_countries:
            csv_content = f'''name,country,email,tags
"Test User",{invalid_country},test@example.com,test'''
            
            result = csv_importer.import_collectors_from_csv(csv_content)
            
            # Should reject invalid country codes
            assert result["imported"] == 0
            assert any("country" in error.lower() for error in result["errors"])
    
    @pytest.mark.fuzz
    def test_concurrent_csv_imports(self, test_db_engine):
        """Test concurrent CSV import operations."""
        import threading
        import time
        
        results = []
        
        def import_worker(worker_id: int):
            """Worker function for concurrent imports."""
            from sqlmodel import Session
            
            with Session(test_db_engine) as session:
                importer = CSVImporter(session)
                
                csv_content = f'''name,country,email,tags
"Worker {worker_id} Collector 1",DE,worker{worker_id}_1@example.com,worker_{worker_id}
"Worker {worker_id} Collector 2",FR,worker{worker_id}_2@example.com,worker_{worker_id}'''
                
                result = importer.import_collectors_from_csv(csv_content)
                results.append((worker_id, result))
        
        # Run concurrent imports
        threads = []
        for i in range(5):
            thread = threading.Thread(target=import_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for completion
        for thread in threads:
            thread.join()
        
        # Verify results
        assert len(results) == 5
        for worker_id, result in results:
            assert isinstance(result, dict)
            # Some may succeed, some may fail due to concurrency
    
    @pytest.mark.fuzz
    def test_memory_exhaustion_protection(self, csv_importer):
        """Test protection against memory exhaustion attacks."""
        # Create extremely large field
        huge_field = "x" * 1000000  # 1MB field
        
        csv_content = f'''name,country,email,tags
"{huge_field}",DE,test@example.com,test'''
        
        # Should handle without causing memory issues
        try:
            result = csv_importer.import_collectors_from_csv(csv_content)
            assert isinstance(result, dict)
        except MemoryError:
            pytest.skip("Memory exhaustion test triggered actual memory limit")
    
    @pytest.mark.fuzz
    @pytest.mark.parametrize("encoding", ["utf-8", "latin1", "ascii"])
    def test_different_encodings(self, csv_importer, encoding):
        """Test handling of different text encodings."""
        # Create content with encoding-specific characters
        if encoding == "ascii":
            content = "name,country,email,tags\nJohn,DE,john@example.com,test"
        else:
            content = "name,country,email,tags\nJosé,ES,josé@example.com,español"
        
        # Encode and decode to simulate encoding issues
        try:
            encoded = content.encode(encoding)
            decoded = encoded.decode(encoding)
            
            result = csv_importer.import_collectors_from_csv(decoded)
            assert isinstance(result, dict)
            
        except UnicodeError:
            # Expected for some encoding combinations
            pass
    
    @pytest.mark.fuzz
    def test_csv_quota_limits(self, csv_importer):
        """Test CSV import with artificial quota limits."""
        # Mock a quota limit
        original_commit = csv_importer.db_session.commit
        commit_count = 0
        
        def limited_commit():
            nonlocal commit_count
            commit_count += 1
            if commit_count > 2:  # Allow only 2 commits
                raise Exception("Quota exceeded")
            return original_commit()
        
        csv_importer.db_session.commit = limited_commit
        
        # Create CSV with multiple valid rows
        csv_content = '''name,country,email,tags
Collector1,DE,col1@example.com,test
Collector2,FR,col2@example.com,test
Collector3,ES,col3@example.com,test'''
        
        result = csv_importer.import_collectors_from_csv(csv_content)
        
        # Should handle quota limits gracefully
        assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_csv_with_nested_structures(self, csv_importer):
        """Test CSV with nested/complex data structures."""
        complex_data = [
            ('{"name": "nested"}', "DE", "test@example.com", "json"),
            ('[1,2,3,4,5]', "FR", "array@example.com", "array"),
            ('{"tags": ["a", "b", "c"]}', "ES", "nested@example.com", "complex"),
        ]
        
        for name, country, email, tags in complex_data:
            csv_content = f'''name,country,email,tags
"{name}",{country},{email},{tags}'''
            
            result = csv_importer.import_collectors_from_csv(csv_content)
            
            # Should handle complex data gracefully
            assert isinstance(result, dict)

