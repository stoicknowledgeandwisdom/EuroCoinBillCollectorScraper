#!/usr/bin/env python3
"""
Fuzz Tests for Message Template Rendering

Tests template rendering robustness with malformed, malicious, and edge case inputs.
"""

import pytest
import random
import string
import json
from typing import Dict, Any, List
from unittest.mock import patch
import re


class TemplateRenderer:
    """Message template rendering functionality for testing."""
    
    def __init__(self):
        self.max_template_size = 100000  # 100KB limit
        self.max_variable_depth = 10     # Prevent deep recursion
        self.safe_variables = True       # Enable variable sanitization
    
    def render_template(self, template: str, variables: Dict[str, Any]) -> Dict[str, Any]:
        """Render a message template with provided variables."""
        result = {
            "rendered": "",
            "errors": [],
            "warnings": [],
            "variables_used": []
        }
        
        try:
            # Check template size limit
            if len(template) > self.max_template_size:
                result["errors"].append(f"Template exceeds size limit ({len(template)} > {self.max_template_size})")
                return result
            
            # Sanitize variables if enabled
            if self.safe_variables:
                variables = self._sanitize_variables(variables)
            
            # Find all template variables
            variable_pattern = r'\{([^}]+)\}'
            found_variables = re.findall(variable_pattern, template)
            
            rendered = template
            
            for var_name in found_variables:
                var_value = self._get_variable_value(var_name, variables, result)
                if var_value is not None:
                    # Replace the variable
                    rendered = rendered.replace(f"{{{var_name}}}", str(var_value))
                    result["variables_used"].append(var_name)
                else:
                    result["warnings"].append(f"Variable '{var_name}' not found in context")
            
            result["rendered"] = rendered
            
        except Exception as e:
            result["errors"].append(f"Template rendering error: {str(e)}")
        
        return result
    
    def _sanitize_variables(self, variables: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize variables to prevent injection attacks."""
        sanitized = {}
        
        for key, value in variables.items():
            # Sanitize key
            clean_key = re.sub(r'[^a-zA-Z0-9_]', '', key)[:50]  # Limit key length
            
            # Sanitize value
            if isinstance(value, str):
                # Remove potential script tags and other dangerous content
                clean_value = re.sub(r'<script[^>]*>.*?</script>', '', value, flags=re.IGNORECASE | re.DOTALL)
                clean_value = re.sub(r'javascript:', '', clean_value, flags=re.IGNORECASE)
                clean_value = re.sub(r'on\w+\s*=', '', clean_value, flags=re.IGNORECASE)
                sanitized[clean_key] = clean_value
            elif isinstance(value, (int, float, bool)):
                sanitized[clean_key] = value
            elif isinstance(value, (list, dict)):
                # Convert complex types to string
                sanitized[clean_key] = str(value)[:1000]  # Limit length
            else:
                sanitized[clean_key] = str(value)[:1000]
        
        return sanitized
    
    def _get_variable_value(self, var_name: str, variables: Dict[str, Any], result: Dict[str, Any]) -> Any:
        """Get variable value with support for nested access."""
        try:
            # Handle simple variable
            if var_name in variables:
                return variables[var_name]
            
            # Handle nested variable (e.g., user.name)
            if '.' in var_name:
                parts = var_name.split('.')
                current = variables
                
                for part in parts:
                    if isinstance(current, dict) and part in current:
                        current = current[part]
                    else:
                        return None
                
                return current
            
            return None
            
        except Exception as e:
            result["warnings"].append(f"Error accessing variable '{var_name}': {str(e)}")
            return None
    
    def validate_template_syntax(self, template: str) -> Dict[str, Any]:
        """Validate template syntax without rendering."""
        result = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "variables": []
        }
        
        try:
            # Check for balanced braces
            brace_count = 0
            in_variable = False
            
            for char in template:
                if char == '{':
                    if in_variable:
                        result["errors"].append("Nested braces not allowed")
                        result["valid"] = False
                    brace_count += 1
                    in_variable = True
                elif char == '}':
                    if not in_variable:
                        result["errors"].append("Unmatched closing brace")
                        result["valid"] = False
                    brace_count -= 1
                    in_variable = False
            
            if brace_count != 0:
                result["errors"].append("Unmatched braces")
                result["valid"] = False
            
            # Extract variables
            variable_pattern = r'\{([^}]+)\}'
            variables = re.findall(variable_pattern, template)
            result["variables"] = list(set(variables))
            
            # Check for empty variables
            if any(not var.strip() for var in variables):
                result["warnings"].append("Empty variable names found")
            
        except Exception as e:
            result["errors"].append(f"Syntax validation error: {str(e)}")
            result["valid"] = False
        
        return result


class TestTemplateRenderingFuzz:
    """Fuzz tests for template rendering functionality."""
    
    @pytest.fixture
    def template_renderer(self):
        """Create template renderer for testing."""
        return TemplateRenderer()
    
    @pytest.mark.fuzz
    def test_empty_template(self, template_renderer):
        """Test rendering empty template."""
        result = template_renderer.render_template("", {})
        
        assert result["rendered"] == ""
        assert len(result["errors"]) == 0
    
    @pytest.mark.fuzz
    def test_template_without_variables(self, template_renderer):
        """Test template with no variables."""
        template = "Hello, this is a static message."
        result = template_renderer.render_template(template, {})
        
        assert result["rendered"] == template
        assert len(result["errors"]) == 0
        assert len(result["variables_used"]) == 0
    
    @pytest.mark.fuzz
    def test_malformed_variable_syntax(self, template_renderer):
        """Test malformed variable syntax."""
        malformed_templates = [
            "Hello {name",           # Missing closing brace
            "Hello name}",           # Missing opening brace
            "Hello {{name}}",        # Double braces
            "Hello {name}{",         # Unmatched brace
            "Hello {name}name}",     # Extra closing brace
            "Hello {}{name}",        # Empty variable
            "Hello {   }",           # Whitespace-only variable
        ]
        
        for template in malformed_templates:
            result = template_renderer.render_template(template, {"name": "Test"})
            # Should handle gracefully without crashing
            assert isinstance(result, dict)
            assert "rendered" in result
    
    @pytest.mark.fuzz
    def test_extremely_long_templates(self, template_renderer):
        """Test handling of extremely long templates."""
        # Test template at size limit
        long_template = "Hello {name}! " * 5000  # ~70KB
        result = template_renderer.render_template(long_template, {"name": "Test"})
        
        if len(long_template) <= template_renderer.max_template_size:
            assert result["rendered"] is not None
        else:
            assert len(result["errors"]) > 0
        
        # Test template exceeding size limit
        huge_template = "x" * (template_renderer.max_template_size + 1000)
        result = template_renderer.render_template(huge_template, {})
        
        assert len(result["errors"]) > 0
        assert "size limit" in result["errors"][0].lower()
    
    @pytest.mark.fuzz
    def test_unicode_and_special_characters(self, template_renderer):
        """Test templates with Unicode and special characters."""
        unicode_templates = [
            "Hello {name}! 🪙💰",
            "Hola {nombre}, ¿cómo estás?",
            "こんにちは {名前}さん",
            "Здравствуй {имя}!",
            "مرحبا {اسم}",
            "Template with \n newlines \t and tabs",
            "Template with \"quotes\" and 'apostrophes'",
        ]
        
        variables = {
            "name": "Test User",
            "nombre": "Usuario",
            "名前": "テスト",
            "имя": "Тест",
            "اسم": "اختبار"
        }
        
        for template in unicode_templates:
            result = template_renderer.render_template(template, variables)
            assert isinstance(result, dict)
            assert "rendered" in result
    
    @pytest.mark.fuzz
    def test_injection_attempts(self, template_renderer, security_test_payloads):
        """Test template injection and security payloads."""
        payloads = security_test_payloads
        
        for category, payload_list in payloads.items():
            for payload in payload_list[:3]:  # Test first 3 of each category
                # Test payload in template
                template = f"Hello {{name}}! {payload}"
                result = template_renderer.render_template(template, {"name": "Test"})
                assert isinstance(result, dict)
                
                # Test payload in variable value
                template = "Hello {name}!"
                result = template_renderer.render_template(template, {"name": payload})
                assert isinstance(result, dict)
                
                # Verify no script execution occurred
                if "rendered" in result and result["rendered"]:
                    # Check that dangerous content was sanitized
                    rendered = result["rendered"].lower()
                    assert "<script" not in rendered
                    assert "javascript:" not in rendered
    
    @pytest.mark.fuzz
    def test_recursive_variable_references(self, template_renderer):
        """Test handling of recursive variable references."""
        # Circular reference
        variables = {
            "a": "{b}",
            "b": "{c}",
            "c": "{a}"
        }
        
        template = "Value: {a}"
        result = template_renderer.render_template(template, variables)
        
        # Should handle without infinite recursion
        assert isinstance(result, dict)
        # Should either resolve partially or report an error
    
    @pytest.mark.fuzz
    def test_nested_variable_access(self, template_renderer):
        """Test nested variable access patterns."""
        variables = {
            "user": {
                "name": "John Doe",
                "profile": {
                    "email": "john@example.com",
                    "settings": {
                        "notifications": True
                    }
                }
            },
            "system": {
                "version": "1.0.0"
            }
        }
        
        templates = [
            "Hello {user.name}!",
            "Email: {user.profile.email}",
            "Notifications: {user.profile.settings.notifications}",
            "Version: {system.version}",
            "Invalid: {user.invalid.path}",
            "Deep: {user.profile.settings.notifications.invalid}",
        ]
        
        for template in templates:
            result = template_renderer.render_template(template, variables)
            assert isinstance(result, dict)
            assert "rendered" in result
    
    @pytest.mark.fuzz
    def test_large_variable_values(self, template_renderer):
        """Test handling of large variable values."""
        large_values = {
            "small": "x" * 100,
            "medium": "x" * 10000,
            "large": "x" * 100000,
            "huge": "x" * 1000000,  # 1MB
        }
        
        for var_name, value in large_values.items():
            template = f"Value: {{{var_name}}}"
            result = template_renderer.render_template(template, {var_name: value})
            
            assert isinstance(result, dict)
            # Should handle or limit large values
    
    @pytest.mark.fuzz
    def test_complex_data_types(self, template_renderer):
        """Test handling of complex variable data types."""
        complex_variables = {
            "list": [1, 2, 3, "text", {"nested": "dict"}],
            "dict": {"key1": "value1", "key2": {"nested": "value2"}},
            "none": None,
            "bool": True,
            "float": 3.14159,
            "function": lambda x: x,  # Should be converted to string
            "object": object(),       # Should be converted to string
        }
        
        for var_name, value in complex_variables.items():
            template = f"Value: {{{var_name}}}"
            result = template_renderer.render_template(template, {var_name: value})
            
            assert isinstance(result, dict)
            # Should convert complex types to strings
    
    @pytest.mark.fuzz
    def test_random_template_generation(self, template_renderer, fuzz_test_data):
        """Test with randomly generated templates."""
        random_string = fuzz_test_data["random_string"]
        
        for _ in range(50):  # Generate 50 random templates
            # Random template structure
            num_variables = random.randint(0, 10)
            template_parts = []
            variables = {}
            
            for i in range(num_variables):
                var_name = random_string(random.randint(1, 20))
                var_value = random_string(random.randint(0, 100))
                
                template_parts.append(random_string(random.randint(0, 50)))
                template_parts.append(f"{{{var_name}}}")
                
                variables[var_name] = var_value
            
            template_parts.append(random_string(random.randint(0, 50)))
            template = "".join(template_parts)
            
            result = template_renderer.render_template(template, variables)
            assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_template_syntax_validation(self, template_renderer):
        """Test template syntax validation with various inputs."""
        test_templates = [
            ("Hello {name}!", True),
            ("Hello {name", False),
            ("Hello name}", False),
            ("Hello {{name}}", False),
            ("{}", False),  # Empty variable
            ("{   }", False),  # Whitespace variable
            ("No variables", True),
            ("{a}{b}{c}", True),
            ("{a.b.c}", True),
            ("{a.b.}", False),  # Ends with dot
            ("{.a.b}", False),  # Starts with dot
        ]
        
        for template, expected_valid in test_templates:
            result = template_renderer.validate_template_syntax(template)
            assert result["valid"] == expected_valid
    
    @pytest.mark.fuzz
    def test_concurrent_template_rendering(self, template_renderer):
        """Test concurrent template rendering operations."""
        import threading
        
        results = []
        
        def render_worker(worker_id: int):
            """Worker function for concurrent rendering."""
            template = f"Worker {{worker_id}} says: {{message}}"
            variables = {
                "worker_id": worker_id,
                "message": f"Hello from worker {worker_id}!"
            }
            
            for i in range(10):  # 10 renders per worker
                result = template_renderer.render_template(template, variables)
                results.append((worker_id, i, result))
        
        # Run concurrent workers
        threads = []
        for i in range(5):
            thread = threading.Thread(target=render_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for completion
        for thread in threads:
            thread.join()
        
        # Verify results
        assert len(results) == 50  # 5 workers * 10 renders each
        for worker_id, render_id, result in results:
            assert isinstance(result, dict)
            assert "rendered" in result
    
    @pytest.mark.fuzz
    def test_template_with_extreme_nesting(self, template_renderer):
        """Test templates with extreme variable nesting."""
        # Create deeply nested variable structure
        deep_vars = {}
        current = deep_vars
        
        for i in range(20):  # 20 levels deep
            key = f"level_{i}"
            if i == 19:  # Last level
                current[key] = f"Deep value at level {i}"
            else:
                current[key] = {}
                current = current[key]
        
        # Create template accessing deep variable
        deep_path = ".".join([f"level_{i}" for i in range(20)])
        template = f"Deep value: {{{deep_path}}}"
        
        result = template_renderer.render_template(template, deep_vars)
        assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_template_memory_exhaustion(self, template_renderer):
        """Test protection against memory exhaustion attacks."""
        # Many variables in template
        variables = {f"var_{i}": f"value_{i}" for i in range(1000)}
        variable_refs = " ".join([f"{{var_{i}}}" for i in range(1000)])
        template = f"Values: {variable_refs}"
        
        result = template_renderer.render_template(template, variables)
        assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    def test_template_with_control_characters(self, template_renderer):
        """Test templates with control characters."""
        control_chars = [
            "\x00",  # Null
            "\x01",  # SOH
            "\x07",  # Bell
            "\x08",  # Backspace
            "\x0B",  # Vertical tab
            "\x0C",  # Form feed
            "\x0E",  # Shift out
            "\x1F",  # Unit separator
            "\x7F",  # Delete
        ]
        
        for char in control_chars:
            template = f"Before{char}{{name}}{char}After"
            result = template_renderer.render_template(template, {"name": "Test"})
            assert isinstance(result, dict)
    
    @pytest.mark.fuzz
    @pytest.mark.parametrize("encoding", ["utf-8", "latin1", "ascii"])
    def test_template_encoding_handling(self, template_renderer, encoding):
        """Test template handling with different encodings."""
        try:
            if encoding == "ascii":
                template = "Hello {name}!"
                variables = {"name": "Test"}
            else:
                template = "Café {name} résumé"
                variables = {"name": "José"}
            
            # Encode and decode to test encoding robustness
            encoded = template.encode(encoding)
            decoded = encoded.decode(encoding)
            
            result = template_renderer.render_template(decoded, variables)
            assert isinstance(result, dict)
            
        except UnicodeError:
            # Expected for some encoding combinations
            pass
    
    @pytest.mark.fuzz
    def test_template_performance_limits(self, template_renderer):
        """Test template performance with stress conditions."""
        # Template with many repeated variables
        template = "{name} " * 1000  # 1000 variable references
        variables = {"name": "Test"}
        
        import time
        start_time = time.time()
        result = template_renderer.render_template(template, variables)
        render_time = time.time() - start_time
        
        assert isinstance(result, dict)
        # Should complete in reasonable time (adjust threshold as needed)
        assert render_time < 5.0, f"Template rendering too slow: {render_time}s"

