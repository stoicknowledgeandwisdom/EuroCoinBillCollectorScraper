#!/usr/bin/env python3
"""
Comprehensive Test Runner

Executes all test layers with proper coverage reporting and result aggregation.
Ensures ≥90% coverage target is met across unit, integration, E2E, and fuzz tests.
"""

import os
import sys
import subprocess
import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional


class TestRunner:
    """Main test runner for all test layers."""
    
    def __init__(self, root_dir: Path):
        self.root_dir = root_dir
        self.coverage_target = 90.0
        self.test_results = {}
        self.start_time = None
        self.end_time = None
    
    def run_all_tests(self, test_types: List[str] = None) -> Dict[str, Any]:
        """Run all test layers and return aggregated results."""
        if test_types is None:
            test_types = ["unit", "integration", "fuzz", "e2e"]
        
        self.start_time = datetime.now()
        print(f"🚀 Starting comprehensive test run at {self.start_time}")
        print(f"📍 Root directory: {self.root_dir}")
        print(f"🎯 Coverage target: {self.coverage_target}%")
        print("=" * 80)
        
        # Setup test environment
        self._setup_environment()
        
        # Run each test layer
        for test_type in test_types:
            print(f"\n📋 Running {test_type.upper()} tests...")
            try:
                result = self._run_test_layer(test_type)
                self.test_results[test_type] = result
                self._print_layer_summary(test_type, result)
            except Exception as e:
                print(f"❌ Error running {test_type} tests: {e}")
                self.test_results[test_type] = {
                    "success": False,
                    "error": str(e),
                    "coverage": 0.0
                }
        
        # Generate final report
        self.end_time = datetime.now()
        final_report = self._generate_final_report()
        self._save_results(final_report)
        
        return final_report
    
    def _setup_environment(self):
        """Set up the test environment."""
        # Ensure test directories exist
        test_dirs = ["tests/unit", "tests/integration", "tests/fuzz", "tests/e2e"]
        for test_dir in test_dirs:
            (self.root_dir / test_dir).mkdir(parents=True, exist_ok=True)
        
        # Create coverage directory
        (self.root_dir / "htmlcov").mkdir(exist_ok=True)
        
        # Set environment variables
        os.environ["PYTHONPATH"] = str(self.root_dir / "src")
        os.environ["TESTING"] = "true"
        os.environ["LOG_LEVEL"] = "ERROR"  # Reduce noise during testing
    
    def _run_test_layer(self, test_type: str) -> Dict[str, Any]:
        """Run a specific test layer."""
        if test_type == "unit":
            return self._run_unit_tests()
        elif test_type == "integration":
            return self._run_integration_tests()
        elif test_type == "fuzz":
            return self._run_fuzz_tests()
        elif test_type == "e2e":
            return self._run_e2e_tests()
        else:
            raise ValueError(f"Unknown test type: {test_type}")
    
    def _run_unit_tests(self) -> Dict[str, Any]:
        """Run unit tests with coverage."""
        cmd = [
            sys.executable, "-m", "pytest",
            "tests/unit/",
            "-v",
            "--tb=short",
            "--cov=src",
            "--cov-report=term-missing",
            "--cov-report=json:coverage_unit.json",
            "--cov-report=html:htmlcov/unit",
            "--cov-branch",
            "--durations=10",
            "-m", "unit"
        ]
        
        result = self._execute_command(cmd)
        coverage = self._extract_coverage("coverage_unit.json")
        
        return {
            "success": result["returncode"] == 0,
            "output": result["output"],
            "error": result["error"],
            "coverage": coverage,
            "duration": result["duration"],
            "test_count": self._extract_test_count(result["output"])
        }
    
    def _run_integration_tests(self) -> Dict[str, Any]:
        """Run integration tests with Docker services."""
        # Check if Docker is available
        docker_available = self._check_docker()
        if not docker_available:
            return {
                "success": False,
                "error": "Docker not available for integration tests",
                "coverage": 0.0,
                "skipped": True
            }
        
        # Start Docker services
        self._start_docker_services()
        
        try:
            cmd = [
                sys.executable, "-m", "pytest",
                "tests/integration/",
                "-v",
                "--tb=short",
                "--cov=src",
                "--cov-append",  # Append to existing coverage
                "--cov-report=json:coverage_integration.json",
                "--cov-report=html:htmlcov/integration",
                "-m", "integration"
            ]
            
            result = self._execute_command(cmd)
            coverage = self._extract_coverage("coverage_integration.json")
            
            return {
                "success": result["returncode"] == 0,
                "output": result["output"],
                "error": result["error"],
                "coverage": coverage,
                "duration": result["duration"],
                "test_count": self._extract_test_count(result["output"])
            }
        finally:
            self._stop_docker_services()
    
    def _run_fuzz_tests(self) -> Dict[str, Any]:
        """Run fuzz tests."""
        cmd = [
            sys.executable, "-m", "pytest",
            "tests/fuzz/",
            "-v",
            "--tb=short",
            "--cov=src",
            "--cov-append",
            "--cov-report=json:coverage_fuzz.json",
            "--cov-report=html:htmlcov/fuzz",
            "-m", "fuzz",
            "--durations=20",  # Fuzz tests may be slower
            "-x"  # Stop on first failure for fuzz tests
        ]
        
        result = self._execute_command(cmd)
        coverage = self._extract_coverage("coverage_fuzz.json")
        
        return {
            "success": result["returncode"] == 0,
            "output": result["output"],
            "error": result["error"],
            "coverage": coverage,
            "duration": result["duration"],
            "test_count": self._extract_test_count(result["output"])
        }
    
    def _run_e2e_tests(self) -> Dict[str, Any]:
        """Run end-to-end tests with Playwright."""
        # Install Playwright browsers if needed
        self._install_playwright_browsers()
        
        cmd = [
            sys.executable, "-m", "pytest",
            "tests/e2e/",
            "-v",
            "--tb=short",
            "--cov=src",
            "--cov-append",
            "--cov-report=json:coverage_e2e.json",
            "--cov-report=html:htmlcov/e2e",
            "-m", "e2e",
            "--durations=30",  # E2E tests are typically slower
            "--maxfail=5"  # Allow some failures but not too many
        ]
        
        result = self._execute_command(cmd)
        coverage = self._extract_coverage("coverage_e2e.json")
        
        return {
            "success": result["returncode"] == 0,
            "output": result["output"],
            "error": result["error"],
            "coverage": coverage,
            "duration": result["duration"],
            "test_count": self._extract_test_count(result["output"])
        }
    
    def _execute_command(self, cmd: List[str]) -> Dict[str, Any]:
        """Execute a command and return results."""
        start_time = time.time()
        
        try:
            result = subprocess.run(
                cmd,
                cwd=self.root_dir,
                capture_output=True,
                text=True,
                timeout=1800  # 30 minute timeout
            )
            
            duration = time.time() - start_time
            
            return {
                "returncode": result.returncode,
                "output": result.stdout,
                "error": result.stderr,
                "duration": duration
            }
        except subprocess.TimeoutExpired:
            return {
                "returncode": -1,
                "output": "",
                "error": "Command timed out",
                "duration": time.time() - start_time
            }
        except Exception as e:
            return {
                "returncode": -1,
                "output": "",
                "error": str(e),
                "duration": time.time() - start_time
            }
    
    def _extract_coverage(self, coverage_file: str) -> float:
        """Extract coverage percentage from coverage JSON file."""
        try:
            coverage_path = self.root_dir / coverage_file
            if coverage_path.exists():
                with open(coverage_path, 'r') as f:
                    coverage_data = json.load(f)
                return coverage_data.get("totals", {}).get("percent_covered", 0.0)
        except Exception as e:
            print(f"⚠️ Could not extract coverage from {coverage_file}: {e}")
        
        return 0.0
    
    def _extract_test_count(self, output: str) -> int:
        """Extract test count from pytest output."""
        try:
            # Look for pattern like "5 passed" or "3 failed, 2 passed"
            import re
            pattern = r'(\d+) passed'
            match = re.search(pattern, output)
            if match:
                return int(match.group(1))
        except Exception:
            pass
        
        return 0
    
    def _check_docker(self) -> bool:
        """Check if Docker is available."""
        try:
            result = subprocess.run(
                ["docker", "--version"],
                capture_output=True,
                timeout=10
            )
            return result.returncode == 0
        except Exception:
            return False
    
    def _start_docker_services(self):
        """Start Docker services for integration tests."""
        print("🐳 Starting Docker services...")
        cmd = [
            "docker-compose", "-f", "infra/compose.test.yml",
            "up", "-d", "database", "redis"
        ]
        
        result = subprocess.run(cmd, cwd=self.root_dir, capture_output=True)
        if result.returncode != 0:
            raise Exception(f"Failed to start Docker services: {result.stderr.decode()}")
        
        # Wait for services to be ready
        time.sleep(10)
        print("✅ Docker services started")
    
    def _stop_docker_services(self):
        """Stop Docker services."""
        print("🐳 Stopping Docker services...")
        cmd = [
            "docker-compose", "-f", "infra/compose.test.yml",
            "down", "-v"
        ]
        
        subprocess.run(cmd, cwd=self.root_dir, capture_output=True)
        print("✅ Docker services stopped")
    
    def _install_playwright_browsers(self):
        """Install Playwright browsers if needed."""
        try:
            # Check if Playwright is installed
            import playwright
            
            # Install browsers
            cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
            result = subprocess.run(cmd, capture_output=True, timeout=300)
            
            if result.returncode == 0:
                print("✅ Playwright browsers installed")
            else:
                print(f"⚠️ Playwright browser installation warning: {result.stderr.decode()}")
                
        except ImportError:
            print("⚠️ Playwright not installed, E2E tests may fail")
        except Exception as e:
            print(f"⚠️ Error installing Playwright browsers: {e}")
    
    def _print_layer_summary(self, test_type: str, result: Dict[str, Any]):
        """Print summary for a test layer."""
        if result.get("skipped"):
            print(f"⏭️ {test_type.upper()} tests skipped: {result.get('error', 'Unknown reason')}")
            return
        
        success_icon = "✅" if result["success"] else "❌"
        coverage = result.get("coverage", 0.0)
        coverage_icon = "✅" if coverage >= self.coverage_target else "⚠️"
        test_count = result.get("test_count", 0)
        duration = result.get("duration", 0)
        
        print(f"{success_icon} {test_type.upper()} Tests: {test_count} tests in {duration:.1f}s")
        print(f"{coverage_icon} Coverage: {coverage:.1f}%")
        
        if not result["success"]:
            print(f"💥 Error: {result.get('error', 'Unknown error')}")
    
    def _generate_final_report(self) -> Dict[str, Any]:
        """Generate final test report."""
        total_duration = (self.end_time - self.start_time).total_seconds()
        
        # Calculate aggregate metrics
        total_tests = sum(r.get("test_count", 0) for r in self.test_results.values())
        successful_layers = sum(1 for r in self.test_results.values() if r.get("success", False))
        total_layers = len([r for r in self.test_results.values() if not r.get("skipped", False)])
        
        # Calculate combined coverage (weighted average)
        coverage_sum = 0.0
        coverage_count = 0
        for result in self.test_results.values():
            if not result.get("skipped", False) and result.get("coverage", 0) > 0:
                coverage_sum += result["coverage"]
                coverage_count += 1
        
        combined_coverage = coverage_sum / coverage_count if coverage_count > 0 else 0.0
        
        # Overall success
        overall_success = (
            successful_layers == total_layers and
            combined_coverage >= self.coverage_target
        )
        
        report = {
            "timestamp": self.end_time.isoformat(),
            "duration": total_duration,
            "overall_success": overall_success,
            "coverage_target": self.coverage_target,
            "combined_coverage": combined_coverage,
            "coverage_met": combined_coverage >= self.coverage_target,
            "total_tests": total_tests,
            "successful_layers": successful_layers,
            "total_layers": total_layers,
            "test_results": self.test_results,
            "summary": {
                "unit": self._layer_summary("unit"),
                "integration": self._layer_summary("integration"),
                "fuzz": self._layer_summary("fuzz"),
                "e2e": self._layer_summary("e2e")
            }
        }
        
        self._print_final_report(report)
        return report
    
    def _layer_summary(self, layer: str) -> Dict[str, Any]:
        """Generate summary for a specific layer."""
        result = self.test_results.get(layer, {})
        return {
            "success": result.get("success", False),
            "skipped": result.get("skipped", False),
            "coverage": result.get("coverage", 0.0),
            "test_count": result.get("test_count", 0),
            "duration": result.get("duration", 0.0)
        }
    
    def _print_final_report(self, report: Dict[str, Any]):
        """Print the final test report."""
        print("\n" + "=" * 80)
        print("📊 FINAL TEST REPORT")
        print("=" * 80)
        
        # Overall status
        status_icon = "✅" if report["overall_success"] else "❌"
        print(f"{status_icon} Overall Status: {'PASS' if report['overall_success'] else 'FAIL'}")
        print(f"⏱️ Total Duration: {report['duration']:.1f}s")
        print(f"🧪 Total Tests: {report['total_tests']}")
        print(f"📈 Combined Coverage: {report['combined_coverage']:.1f}% (target: {report['coverage_target']}%)")
        
        # Coverage status
        coverage_icon = "✅" if report["coverage_met"] else "❌"
        print(f"{coverage_icon} Coverage Target: {'MET' if report['coverage_met'] else 'NOT MET'}")
        
        # Layer summary
        print("\n📋 Test Layer Summary:")
        for layer, summary in report["summary"].items():
            if summary["skipped"]:
                print(f"  ⏭️ {layer.upper()}: SKIPPED")
            else:
                status = "PASS" if summary["success"] else "FAIL"
                coverage = summary["coverage"]
                tests = summary["test_count"]
                duration = summary["duration"]
                print(f"  {'✅' if summary['success'] else '❌'} {layer.upper()}: {status} - {tests} tests, {coverage:.1f}% coverage, {duration:.1f}s")
        
        # Recommendations
        print("\n💡 Recommendations:")
        if not report["coverage_met"]:
            print("  • Increase test coverage to meet 90% target")
        if report["successful_layers"] < report["total_layers"]:
            print("  • Fix failing test layers")
        if report["total_tests"] == 0:
            print("  • Add more comprehensive tests")
        
        print("\n📁 Detailed reports available in:")
        print("  • htmlcov/ - HTML coverage reports")
        print("  • coverage_*.json - JSON coverage data")
        print("  • test_results.json - Complete test results")
    
    def _save_results(self, report: Dict[str, Any]):
        """Save test results to file."""
        results_file = self.root_dir / "test_results.json"
        try:
            with open(results_file, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"💾 Results saved to {results_file}")
        except Exception as e:
            print(f"⚠️ Could not save results: {e}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Run comprehensive test suite")
    parser.add_argument(
        "--types",
        nargs="+",
        choices=["unit", "integration", "fuzz", "e2e"],
        default=["unit", "integration", "fuzz", "e2e"],
        help="Test types to run"
    )
    parser.add_argument(
        "--coverage-target",
        type=float,
        default=90.0,
        help="Coverage target percentage (default: 90.0)"
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Root directory of the project"
    )
    
    args = parser.parse_args()
    
    # Initialize test runner
    runner = TestRunner(args.root)
    runner.coverage_target = args.coverage_target
    
    # Run tests
    try:
        report = runner.run_all_tests(args.types)
        
        # Exit with appropriate code
        exit_code = 0 if report["overall_success"] else 1
        sys.exit(exit_code)
        
    except KeyboardInterrupt:
        print("\n🛑 Test run interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"💥 Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

