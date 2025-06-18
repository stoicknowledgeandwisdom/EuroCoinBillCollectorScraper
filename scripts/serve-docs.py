#!/usr/bin/env python3
"""
Documentation Server Script for Euro Coin Bill Collector Scraper

This script provides easy commands to build, serve, and deploy the project documentation.
It handles MkDocs operations and ensures all dependencies are available.
"""

import argparse
import subprocess
import sys
import os
from pathlib import Path
import webbrowser
import time


def run_command(command, check=True, capture_output=False):
    """Run a shell command and handle errors."""
    print(f"🔧 Running: {command}")
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=check,
            capture_output=capture_output,
            text=True
        )
        if capture_output:
            return result.stdout.strip()
        return result.returncode == 0
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: {e}")
        return False


def check_mkdocs_installed():
    """Check if MkDocs and dependencies are installed."""
    print("🔍 Checking MkDocs installation...")
    
    try:
        result = subprocess.run(
            ["mkdocs", "--version"],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✅ MkDocs found: {result.stdout.strip()}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ MkDocs not found")
        return False


def install_docs_dependencies():
    """Install documentation dependencies."""
    print("📦 Installing documentation dependencies...")
    
    requirements_file = Path("requirements_docs.txt")
    if not requirements_file.exists():
        print("❌ requirements_docs.txt not found")
        return False
    
    return run_command(f"pip install -r {requirements_file}")


def build_docs(clean=True):
    """Build the documentation."""
    print("🏗️ Building documentation...")
    
    command = "mkdocs build"
    if clean:
        command += " --clean"
    
    return run_command(command)


def serve_docs(port=8000, dev_addr="127.0.0.1", open_browser=True):
    """Serve documentation locally."""
    print(f"🚀 Starting documentation server on http://{dev_addr}:{port}")
    
    # Start the server in a separate process
    command = f"mkdocs serve --dev-addr {dev_addr}:{port}"
    
    if open_browser:
        # Wait a moment for server to start, then open browser
        def open_browser_delayed():
            time.sleep(2)
            url = f"http://{dev_addr}:{port}"
            print(f"🌐 Opening browser: {url}")
            webbrowser.open(url)
        
        import threading
        browser_thread = threading.Thread(target=open_browser_delayed)
        browser_thread.daemon = True
        browser_thread.start()
    
    try:
        run_command(command, check=False)
    except KeyboardInterrupt:
        print("\n👋 Documentation server stopped")


def deploy_docs():
    """Deploy documentation to GitHub Pages."""
    print("🚀 Deploying documentation to GitHub Pages...")
    
    # Check if we're in a git repository
    if not Path(".git").exists():
        print("❌ Not in a git repository")
        return False
    
    # Check if we're on main branch
    current_branch = run_command("git branch --show-current", capture_output=True)
    if current_branch != "main":
        print(f"⚠️ Warning: Not on main branch (current: {current_branch})")
        response = input("Continue? (y/N): ")
        if response.lower() != 'y':
            return False
    
    # Deploy with mkdocs gh-deploy
    return run_command("mkdocs gh-deploy --clean --message 'Deploy documentation'")


def validate_docs():
    """Validate documentation for common issues."""
    print("🔍 Validating documentation...")
    
    # Check for broken links (basic check)
    print("📋 Checking for common issues...")
    
    issues = []
    
    # Check if mkdocs.yml exists
    if not Path("mkdocs.yml").exists():
        issues.append("mkdocs.yml not found")
    
    # Check if docs directory exists
    if not Path("docs").exists():
        issues.append("docs/ directory not found")
    
    # Check if index.md exists
    if not Path("docs/index.md").exists():
        issues.append("docs/index.md not found")
    
    if issues:
        print("❌ Validation issues found:")
        for issue in issues:
            print(f"  - {issue}")
        return False
    
    print("✅ Basic validation passed")
    return True


def main():
    """Main CLI interface."""
    parser = argparse.ArgumentParser(
        description="Euro Coin Bill Collector Scraper Documentation Tools",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s serve                    # Serve docs locally
  %(prog)s serve --port 8080        # Serve on custom port
  %(prog)s build                    # Build static documentation
  %(prog)s deploy                   # Deploy to GitHub Pages
  %(prog)s install                  # Install dependencies
  %(prog)s validate                 # Validate documentation
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Serve command
    serve_parser = subparsers.add_parser("serve", help="Serve documentation locally")
    serve_parser.add_argument("--port", type=int, default=8000, help="Port to serve on")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    serve_parser.add_argument("--no-browser", action="store_true", help="Don't open browser")
    
    # Build command
    build_parser = subparsers.add_parser("build", help="Build static documentation")
    build_parser.add_argument("--no-clean", action="store_true", help="Don't clean output directory")
    
    # Deploy command
    subparsers.add_parser("deploy", help="Deploy documentation to GitHub Pages")
    
    # Install command
    subparsers.add_parser("install", help="Install documentation dependencies")
    
    # Validate command
    subparsers.add_parser("validate", help="Validate documentation")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Change to project root directory
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    os.chdir(project_root)
    
    print(f"📁 Working directory: {project_root}")
    
    # Execute commands
    if args.command == "install":
        if not install_docs_dependencies():
            sys.exit(1)
    
    elif args.command == "validate":
        if not validate_docs():
            sys.exit(1)
    
    elif args.command == "build":
        if not check_mkdocs_installed():
            print("💡 Try running: python scripts/serve-docs.py install")
            sys.exit(1)
        
        if not validate_docs():
            sys.exit(1)
        
        if not build_docs(clean=not args.no_clean):
            sys.exit(1)
        
        print("✅ Documentation built successfully!")
        print("📁 Output directory: site/")
    
    elif args.command == "serve":
        if not check_mkdocs_installed():
            print("💡 Try running: python scripts/serve-docs.py install")
            sys.exit(1)
        
        if not validate_docs():
            sys.exit(1)
        
        serve_docs(
            port=args.port,
            dev_addr=args.host,
            open_browser=not args.no_browser
        )
    
    elif args.command == "deploy":
        if not check_mkdocs_installed():
            print("💡 Try running: python scripts/serve-docs.py install")
            sys.exit(1)
        
        if not validate_docs():
            sys.exit(1)
        
        if not deploy_docs():
            sys.exit(1)
        
        print("✅ Documentation deployed successfully!")
        print("🌐 Available at: https://eurocoincollectorscraper.github.io/EuroCoinBillCollectorScraper/")


if __name__ == "__main__":
    main()

