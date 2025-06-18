#!/usr/bin/env python3
"""
End-to-End Tests for Dashboard Flows

Tests complete user workflows using Playwright for browser automation.
"""

import pytest
import asyncio
from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from typing import Dict, Any
import os
import time


class DashboardTestBase:
    """Base class for dashboard E2E tests."""
    
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
    
    async def login(self, username: str = "admin", password: str = "test_password"):
        """Login to the dashboard."""
        await self.page.goto(f"{self.base_url}/login")
        await self.page.fill('input[name="username"]', username)
        await self.page.fill('input[name="password"]', password)
        await self.page.click('button[type="submit"]')
        
        # Wait for redirect to dashboard
        await self.page.wait_for_url(f"{self.base_url}/dashboard")
    
    async def logout(self):
        """Logout from the dashboard."""
        await self.page.click('button:has-text("Logout")')
        await self.page.wait_for_url(f"{self.base_url}/login")
    
    async def navigate_to_collectors(self):
        """Navigate to collectors page."""
        await self.page.click('a:has-text("Collectors")')
        await self.page.wait_for_url(f"{self.base_url}/collectors")
    
    async def navigate_to_communications(self):
        """Navigate to communications page."""
        await self.page.click('a:has-text("Communications")')
        await self.page.wait_for_url(f"{self.base_url}/communications")
    
    async def navigate_to_settings(self):
        """Navigate to settings page."""
        await self.page.click('a:has-text("Settings")')
        await self.page.wait_for_url(f"{self.base_url}/settings")


@pytest.fixture(scope="session")
async def browser():
    """Create browser instance for the test session."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-gpu',
                '--disable-extensions',
                '--disable-background-timer-throttling',
                '--disable-backgrounding-occluded-windows',
                '--disable-renderer-backgrounding',
            ]
        )
        yield browser
        await browser.close()


@pytest.fixture
async def context(browser):
    """Create browser context for each test."""
    context = await browser.new_context(
        viewport={"width": 1280, "height": 720},
        ignore_https_errors=True,
        permissions=["notifications"]
    )
    yield context
    await context.close()


@pytest.fixture
async def page(context):
    """Create page for each test."""
    page = await context.new_page()
    yield page
    await page.close()


@pytest.fixture
def dashboard_test(page, playwright_config):
    """Create dashboard test helper."""
    base_url = playwright_config["base_url"]
    return DashboardTestBase(page, base_url)


class TestDashboardAuthentication:
    """Test authentication flows."""
    
    @pytest.mark.e2e
    async def test_login_success(self, dashboard_test):
        """Test successful login flow."""
        await dashboard_test.login()
        
        # Verify we're on the dashboard
        assert "/dashboard" in dashboard_test.page.url
        
        # Check for welcome message or dashboard elements
        await dashboard_test.page.wait_for_selector('h1:has-text("Dashboard")')
    
    @pytest.mark.e2e
    async def test_login_invalid_credentials(self, dashboard_test):
        """Test login with invalid credentials."""
        await dashboard_test.page.goto(f"{dashboard_test.base_url}/login")
        await dashboard_test.page.fill('input[name="username"]', "invalid")
        await dashboard_test.page.fill('input[name="password"]', "invalid")
        await dashboard_test.page.click('button[type="submit"]')
        
        # Should see error message
        await dashboard_test.page.wait_for_selector('.error-message')
        error_text = await dashboard_test.page.text_content('.error-message')
        assert "invalid" in error_text.lower() or "incorrect" in error_text.lower()
    
    @pytest.mark.e2e
    async def test_logout_flow(self, dashboard_test):
        """Test logout functionality."""
        await dashboard_test.login()
        await dashboard_test.logout()
        
        # Should redirect to login page
        assert "/login" in dashboard_test.page.url
    
    @pytest.mark.e2e
    async def test_protected_route_redirect(self, dashboard_test):
        """Test that protected routes redirect to login."""
        # Try to access dashboard without login
        await dashboard_test.page.goto(f"{dashboard_test.base_url}/dashboard")
        
        # Should redirect to login
        await dashboard_test.page.wait_for_url(f"{dashboard_test.base_url}/login")


class TestCollectorManagement:
    """Test collector management workflows."""
    
    @pytest.mark.e2e
    async def test_view_collectors_list(self, dashboard_test):
        """Test viewing collectors list."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Wait for collectors table to load
        await dashboard_test.page.wait_for_selector('table.collectors-table')
        
        # Check table headers
        headers = await dashboard_test.page.locator('th').all_text_contents()
        expected_headers = ['Name', 'Country', 'Tags', 'Created', 'Actions']
        for header in expected_headers:
            assert any(header.lower() in h.lower() for h in headers)
    
    @pytest.mark.e2e
    async def test_add_new_collector(self, dashboard_test):
        """Test adding a new collector."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Click add collector button
        await dashboard_test.page.click('button:has-text("Add Collector")')
        
        # Fill collector form
        await dashboard_test.page.fill('input[name="name"]', "E2E Test Collector")
        await dashboard_test.page.select_option('select[name="country"]', "DE")
        await dashboard_test.page.fill('input[name="tags"]', "euro_coins,e2e_test")
        await dashboard_test.page.fill('input[name="source_url"]', "https://test.example.com")
        
        # Submit form
        await dashboard_test.page.click('button[type="submit"]')
        
        # Wait for success message
        await dashboard_test.page.wait_for_selector('.success-message')
        
        # Verify collector appears in list
        await dashboard_test.page.wait_for_selector('td:has-text("E2E Test Collector")')
    
    @pytest.mark.e2e
    async def test_edit_collector(self, dashboard_test):
        """Test editing an existing collector."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # First add a collector to edit
        await dashboard_test.page.click('button:has-text("Add Collector")')
        await dashboard_test.page.fill('input[name="name"]', "Edit Test Collector")
        await dashboard_test.page.select_option('select[name="country"]', "DE")
        await dashboard_test.page.click('button[type="submit"]')
        await dashboard_test.page.wait_for_selector('.success-message')
        
        # Now edit the collector
        await dashboard_test.page.click('tr:has-text("Edit Test Collector") .edit-button')
        
        # Update the name
        await dashboard_test.page.fill('input[name="name"]', "Updated Test Collector")
        await dashboard_test.page.click('button[type="submit"]')
        
        # Verify update
        await dashboard_test.page.wait_for_selector('td:has-text("Updated Test Collector")')
    
    @pytest.mark.e2e
    async def test_delete_collector(self, dashboard_test):
        """Test deleting a collector."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Add collector to delete
        await dashboard_test.page.click('button:has-text("Add Collector")')
        await dashboard_test.page.fill('input[name="name"]', "Delete Test Collector")
        await dashboard_test.page.select_option('select[name="country"]', "DE")
        await dashboard_test.page.click('button[type="submit"]')
        await dashboard_test.page.wait_for_selector('.success-message')
        
        # Delete the collector
        await dashboard_test.page.click('tr:has-text("Delete Test Collector") .delete-button')
        
        # Confirm deletion
        await dashboard_test.page.click('button:has-text("Confirm")')
        
        # Verify collector is removed
        await dashboard_test.page.wait_for_function(
            "!document.querySelector('td:has-text(\"Delete Test Collector\")')"
        )
    
    @pytest.mark.e2e
    async def test_collector_search(self, dashboard_test):
        """Test collector search functionality."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Add test collectors
        test_collectors = [
            ("Search Test 1", "DE"),
            ("Search Test 2", "FR"),
            ("Other Collector", "ES")
        ]
        
        for name, country in test_collectors:
            await dashboard_test.page.click('button:has-text("Add Collector")')
            await dashboard_test.page.fill('input[name="name"]', name)
            await dashboard_test.page.select_option('select[name="country"]', country)
            await dashboard_test.page.click('button[type="submit"]')
            await dashboard_test.page.wait_for_selector('.success-message')
        
        # Test search
        await dashboard_test.page.fill('input[name="search"]', "Search Test")
        await dashboard_test.page.press('input[name="search"]', 'Enter')
        
        # Verify search results
        await dashboard_test.page.wait_for_selector('td:has-text("Search Test 1")')
        await dashboard_test.page.wait_for_selector('td:has-text("Search Test 2")')
        
        # Verify other collector is not shown
        other_collector = dashboard_test.page.locator('td:has-text("Other Collector")')
        assert await other_collector.count() == 0
    
    @pytest.mark.e2e
    async def test_collector_pagination(self, dashboard_test):
        """Test collector list pagination."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Add multiple collectors (assuming 10 per page)
        for i in range(15):
            await dashboard_test.page.click('button:has-text("Add Collector")')
            await dashboard_test.page.fill('input[name="name"]', f"Pagination Test {i}")
            await dashboard_test.page.select_option('select[name="country"]', "DE")
            await dashboard_test.page.click('button[type="submit"]')
            await dashboard_test.page.wait_for_selector('.success-message')
        
        # Check pagination controls appear
        await dashboard_test.page.wait_for_selector('.pagination')
        
        # Go to next page
        await dashboard_test.page.click('.pagination .next')
        
        # Verify we're on page 2
        await dashboard_test.page.wait_for_selector('.pagination .active:has-text("2")')


class TestCommunicationWorkflows:
    """Test communication management workflows."""
    
    @pytest.mark.e2e
    async def test_view_communications_list(self, dashboard_test):
        """Test viewing communications list."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_communications()
        
        # Wait for communications table
        await dashboard_test.page.wait_for_selector('table.communications-table')
        
        # Check table headers
        headers = await dashboard_test.page.locator('th').all_text_contents()
        expected_headers = ['Collector', 'Channel', 'Direction', 'Status', 'Date', 'Actions']
        for header in expected_headers:
            assert any(header.lower() in h.lower() for h in headers)
    
    @pytest.mark.e2e
    async def test_send_message_workflow(self, dashboard_test):
        """Test sending a message to a collector."""
        await dashboard_test.login()
        
        # First create a collector
        await dashboard_test.navigate_to_collectors()
        await dashboard_test.page.click('button:has-text("Add Collector")')
        await dashboard_test.page.fill('input[name="name"]', "Message Test Collector")
        await dashboard_test.page.select_option('select[name="country"]', "DE")
        await dashboard_test.page.click('button[type="submit"]')
        await dashboard_test.page.wait_for_selector('.success-message')
        
        # Go to communications
        await dashboard_test.navigate_to_communications()
        
        # Send new message
        await dashboard_test.page.click('button:has-text("Send Message")')
        
        # Fill message form
        await dashboard_test.page.select_option('select[name="collector"]', "Message Test Collector")
        await dashboard_test.page.select_option('select[name="channel"]', "email")
        await dashboard_test.page.fill('input[name="subject"]', "E2E Test Message")
        await dashboard_test.page.fill('textarea[name="body"]', "This is a test message from E2E tests.")
        
        # Send message
        await dashboard_test.page.click('button[type="submit"]')
        
        # Verify message appears in list
        await dashboard_test.page.wait_for_selector('td:has-text("E2E Test Message")')
    
    @pytest.mark.e2e
    async def test_message_status_updates(self, dashboard_test):
        """Test message status updates."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_communications()
        
        # Find a pending message and update status
        await dashboard_test.page.click('tr:has-text("pending") .status-dropdown')
        await dashboard_test.page.click('option:has-text("sent")')
        
        # Verify status update
        await dashboard_test.page.wait_for_selector('td:has-text("sent")')
    
    @pytest.mark.e2e
    async def test_message_filtering(self, dashboard_test):
        """Test message filtering by channel/status."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_communications()
        
        # Filter by email channel
        await dashboard_test.page.select_option('select[name="channel_filter"]', "email")
        
        # Wait for filter to apply
        await dashboard_test.page.wait_for_timeout(1000)
        
        # Verify only email messages are shown
        channel_cells = await dashboard_test.page.locator('td.channel').all_text_contents()
        for cell in channel_cells:
            assert "email" in cell.lower()


class TestCSVImportWorkflow:
    """Test CSV import functionality."""
    
    @pytest.mark.e2e
    async def test_csv_import_success(self, dashboard_test, sample_csv_file):
        """Test successful CSV import."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Click import button
        await dashboard_test.page.click('button:has-text("Import CSV")')
        
        # Upload CSV file
        await dashboard_test.page.set_input_files('input[type="file"]', sample_csv_file)
        
        # Start import
        await dashboard_test.page.click('button:has-text("Import")')
        
        # Wait for import completion
        await dashboard_test.page.wait_for_selector('.import-success')
        
        # Verify imported collectors appear
        await dashboard_test.page.wait_for_selector('td:has-text("John Collector")')
        await dashboard_test.page.wait_for_selector('td:has-text("Maria Collector")')
    
    @pytest.mark.e2e
    async def test_csv_import_validation_errors(self, dashboard_test, temp_directory):
        """Test CSV import with validation errors."""
        # Create invalid CSV
        invalid_csv = os.path.join(temp_directory, "invalid.csv")
        with open(invalid_csv, "w") as f:
            f.write("name,country,email,tags\n")
            f.write(",DE,invalid@example.com,test\n")  # Missing name
            f.write("Test,INVALID,test@example.com,test\n")  # Invalid country
        
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Import invalid CSV
        await dashboard_test.page.click('button:has-text("Import CSV")')
        await dashboard_test.page.set_input_files('input[type="file"]', invalid_csv)
        await dashboard_test.page.click('button:has-text("Import")')
        
        # Should show validation errors
        await dashboard_test.page.wait_for_selector('.import-errors')
        error_text = await dashboard_test.page.text_content('.import-errors')
        assert "name is required" in error_text.lower()
        assert "invalid country" in error_text.lower()


class TestDashboardPerformance:
    """Test dashboard performance and responsiveness."""
    
    @pytest.mark.e2e
    @pytest.mark.performance
    async def test_page_load_times(self, dashboard_test, performance_timer):
        """Test page load performance."""
        await dashboard_test.login()
        
        # Test dashboard load time
        performance_timer.start()
        await dashboard_test.page.goto(f"{dashboard_test.base_url}/dashboard")
        await dashboard_test.page.wait_for_load_state("networkidle")
        performance_timer.stop()
        
        dashboard_load_time = performance_timer.elapsed
        assert dashboard_load_time < 3.0, f"Dashboard load too slow: {dashboard_load_time}s"
        
        # Test collectors page load time
        performance_timer.start()
        await dashboard_test.navigate_to_collectors()
        await dashboard_test.page.wait_for_load_state("networkidle")
        performance_timer.stop()
        
        collectors_load_time = performance_timer.elapsed
        assert collectors_load_time < 3.0, f"Collectors page load too slow: {collectors_load_time}s"
    
    @pytest.mark.e2e
    @pytest.mark.performance
    async def test_large_table_performance(self, dashboard_test):
        """Test performance with large data tables."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Add many collectors quickly (simulate existing data)
        for i in range(100):
            await dashboard_test.page.evaluate(f"""
                fetch('/api/collectors', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{
                        name: 'Performance Test {i}',
                        country: 'DE',
                        tags: ['performance', 'test']
                    }})
                }})
            """)
        
        # Reload page and measure render time
        start_time = time.time()
        await dashboard_test.page.reload()
        await dashboard_test.page.wait_for_selector('table.collectors-table')
        load_time = time.time() - start_time
        
        assert load_time < 5.0, f"Large table load too slow: {load_time}s"


class TestDashboardAccessibility:
    """Test dashboard accessibility features."""
    
    @pytest.mark.e2e
    async def test_keyboard_navigation(self, dashboard_test):
        """Test keyboard navigation throughout the dashboard."""
        await dashboard_test.login()
        
        # Test tab navigation
        await dashboard_test.page.keyboard.press("Tab")
        focused_element = await dashboard_test.page.evaluate("document.activeElement.tagName")
        assert focused_element in ["A", "BUTTON", "INPUT"]
        
        # Test Enter key on focused element
        await dashboard_test.page.keyboard.press("Enter")
        
        # Should navigate or activate the element
        await dashboard_test.page.wait_for_timeout(500)
    
    @pytest.mark.e2e
    async def test_aria_labels_present(self, dashboard_test):
        """Test that ARIA labels are present for accessibility."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Check for ARIA labels on important elements
        add_button = dashboard_test.page.locator('button:has-text("Add Collector")')
        aria_label = await add_button.get_attribute("aria-label")
        assert aria_label is not None or await add_button.text_content()
        
        # Check table has appropriate ARIA attributes
        table = dashboard_test.page.locator('table.collectors-table')
        role = await table.get_attribute("role")
        assert role == "table" or await table.get_attribute("aria-label")


class TestDashboardResponsiveness:
    """Test dashboard responsiveness across different screen sizes."""
    
    @pytest.mark.e2e
    @pytest.mark.parametrize("viewport", [
        {"width": 320, "height": 568},   # Mobile
        {"width": 768, "height": 1024},  # Tablet
        {"width": 1920, "height": 1080}  # Desktop
    ])
    async def test_responsive_design(self, dashboard_test, viewport):
        """Test dashboard layout across different screen sizes."""
        await dashboard_test.page.set_viewport_size(viewport["width"], viewport["height"])
        await dashboard_test.login()
        
        # Check that navigation is accessible
        if viewport["width"] < 768:  # Mobile
            # Should have mobile menu toggle
            menu_toggle = dashboard_test.page.locator('.mobile-menu-toggle')
            assert await menu_toggle.count() > 0
        else:
            # Should have full navigation visible
            nav_menu = dashboard_test.page.locator('.main-navigation')
            assert await nav_menu.is_visible()
        
        # Check table responsiveness
        await dashboard_test.navigate_to_collectors()
        table = dashboard_test.page.locator('table.collectors-table')
        
        if viewport["width"] < 768:
            # Table should be scrollable or cards on mobile
            assert await table.is_visible() or await dashboard_test.page.locator('.collector-cards').count() > 0
        else:
            # Full table should be visible
            assert await table.is_visible()


class TestDashboardErrorHandling:
    """Test error handling in dashboard flows."""
    
    @pytest.mark.e2e
    async def test_network_error_handling(self, dashboard_test):
        """Test handling of network errors."""
        await dashboard_test.login()
        
        # Simulate network failure
        await dashboard_test.page.route('**/api/**', lambda route: route.abort())
        
        # Try to perform an action that requires API call
        await dashboard_test.navigate_to_collectors()
        await dashboard_test.page.click('button:has-text("Add Collector")')
        await dashboard_test.page.fill('input[name="name"]', "Network Error Test")
        await dashboard_test.page.select_option('select[name="country"]', "DE")
        await dashboard_test.page.click('button[type="submit"]')
        
        # Should show error message
        await dashboard_test.page.wait_for_selector('.error-message')
        error_text = await dashboard_test.page.text_content('.error-message')
        assert "error" in error_text.lower() or "failed" in error_text.lower()
    
    @pytest.mark.e2e
    async def test_validation_error_display(self, dashboard_test):
        """Test form validation error display."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Submit form with invalid data
        await dashboard_test.page.click('button:has-text("Add Collector")')
        # Leave name empty
        await dashboard_test.page.select_option('select[name="country"]', "INVALID")
        await dashboard_test.page.click('button[type="submit"]')
        
        # Should show validation errors
        await dashboard_test.page.wait_for_selector('.field-error')
        name_error = await dashboard_test.page.text_content('.field-error')
        assert "required" in name_error.lower() or "invalid" in name_error.lower()


class TestDashboardSecurity:
    """Test security aspects of the dashboard."""
    
    @pytest.mark.e2e
    async def test_xss_prevention(self, dashboard_test):
        """Test XSS prevention in user inputs."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Try to inject script in collector name
        malicious_name = '<script>alert("XSS")</script>'
        
        await dashboard_test.page.click('button:has-text("Add Collector")')
        await dashboard_test.page.fill('input[name="name"]', malicious_name)
        await dashboard_test.page.select_option('select[name="country"]', "DE")
        await dashboard_test.page.click('button[type="submit"]')
        
        # Should either sanitize or reject the input
        # Script should not execute
        page_content = await dashboard_test.page.content()
        assert '<script>alert("XSS")</script>' not in page_content
    
    @pytest.mark.e2e
    async def test_session_timeout(self, dashboard_test):
        """Test session timeout handling."""
        await dashboard_test.login()
        
        # Simulate session expiry by clearing cookies
        await dashboard_test.page.context.clear_cookies()
        
        # Try to access protected page
        await dashboard_test.page.goto(f"{dashboard_test.base_url}/collectors")
        
        # Should redirect to login
        await dashboard_test.page.wait_for_url(f"{dashboard_test.base_url}/login")
    
    @pytest.mark.e2e
    async def test_csrf_protection(self, dashboard_test):
        """Test CSRF protection on forms."""
        await dashboard_test.login()
        await dashboard_test.navigate_to_collectors()
        
        # Check that forms include CSRF tokens
        await dashboard_test.page.click('button:has-text("Add Collector")')
        csrf_input = dashboard_test.page.locator('input[name="csrf_token"]')
        assert await csrf_input.count() > 0
        
        # Verify token has value
        csrf_value = await csrf_input.get_attribute("value")
        assert csrf_value and len(csrf_value) > 10

