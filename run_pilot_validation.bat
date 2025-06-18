@echo off
REM
REM Pilot Validation Runner Script (Windows)
REM =======================================
REM
REM Runs the pilot validation with different configurations for 
REM EuroCoinBillCollector Step 15: Pilot Launch & Iterative Improvement
REM

setlocal enabledelayedexpansion

REM Default configuration
set CONFIG_FILE=pilot_config.json
set DRY_RUN=false
set VERBOSE=false

REM Function to print status messages
:print_status
echo [INFO] %~1
goto :eof

:print_success
echo [SUCCESS] %~1
goto :eof

:print_warning
echo [WARNING] %~1
goto :eof

:print_error
echo [ERROR] %~1
goto :eof

REM Function to show usage
:show_usage
echo Usage: %0 [OPTIONS]
echo.
echo Run EuroCoinBillCollector Pilot Validation (Step 15)
echo.
echo OPTIONS:
echo     --config FILE       Configuration file (default: pilot_config.json)
echo     --dry-run          Run without sending actual emails
echo     --verbose          Enable verbose logging
echo     --help             Show this help message
echo     --setup            Setup pilot validation environment
echo     --clean            Clean up pilot validation files
echo     --report           Show latest validation report
echo.
echo EXAMPLES:
echo     %0 --dry-run                    # Safe dry run
echo     %0 --config prod_config.json    # Use production config
echo     %0 --setup                      # Setup environment first
echo.
echo VALIDATION PHASES:
echo     1. Limited Scraping (≤ 3 sites, ≤ 100 contacts)
echo     2. GDPR Consent Capture Testing  
echo     3. Email Deliverability Validation
echo     4. Unsubscribe Flow Testing
echo     5. GitHub Issue Creation for Sprint 2
echo.
goto :eof

REM Function to setup pilot validation environment
:setup_environment
call :print_status "Setting up pilot validation environment..."

REM Create required directories
if not exist "data" mkdir data
if not exist "logs" mkdir logs

REM Check if configuration exists
if not exist "%CONFIG_FILE%" (
    if exist "pilot_config.template.json" (
        call :print_status "Creating configuration from template..."
        copy pilot_config.template.json "%CONFIG_FILE%" >nul
        call :print_warning "Please edit %CONFIG_FILE% with your settings before running validation"
    ) else (
        call :print_error "No configuration template found. Please create %CONFIG_FILE%"
        exit /b 1
    )
)

REM Check Python dependencies
call :print_status "Checking Python dependencies..."
python -c "import sys; sys.path.append('src'); from scrapers import create_spider; print('✓ Dependencies available')" 2>nul
if errorlevel 1 (
    call :print_error "Missing Python dependencies or src modules not found"
    exit /b 1
)

call :print_success "Environment setup completed successfully"
goto :eof

REM Function to clean up pilot validation files
:cleanup_files
call :print_status "Cleaning up pilot validation files..."

REM Remove databases
if exist "data\pilot_validation.db" del "data\pilot_validation.db"
if exist "data\pilot_consent.db" del "data\pilot_consent.db"

REM Remove old reports (keep last 5)
for /f "skip=5" %%i in ('dir /b /o-d pilot_validation_report_*.json 2^>nul') do del "%%i" 2>nul

call :print_success "Cleanup completed"
goto :eof

REM Function to show latest validation report
:show_report
for /f %%i in ('dir /b /o-d pilot_validation_report_*.json 2^>nul') do (
    set LATEST_REPORT=%%i
    goto :found_report
)

call :print_warning "No validation reports found"
goto :eof

:found_report
call :print_status "Latest Validation Report: !LATEST_REPORT!"
echo.

python -c "
import json
try:
    with open('!LATEST_REPORT!', 'r') as f:
        report = json.load(f)
    
    summary = report.get('validation_summary', {})
    scraping = report.get('scraping_results', {})
    issues = report.get('issues', [])
    
    print('=' * 60)
    print('PILOT VALIDATION REPORT SUMMARY')
    print('=' * 60)
    print(f'Duration: {summary.get(\"duration_seconds\", 0):.1f} seconds')
    print(f'Total Issues: {summary.get(\"total_issues\", 0)}')
    print(f'High Severity: {summary.get(\"high_severity_issues\", 0)}')
    print(f'Contacts Scraped: {scraping.get(\"total_contacts\", 0)}')
    print(f'Sites Tested: {scraping.get(\"sites_tested\", 0)}')
    
    if issues:
        print('\nTop Issues:')
        for issue in issues[:3]:
            severity = issue.get('severity', 'unknown').upper()
            title = issue.get('title', 'Unknown')
            print(f'  [{severity}] {title}')
    
    print('=' * 60)
    
except Exception as e:
    print(f'Error reading report: {e}')
"
goto :eof

REM Function to validate configuration
:validate_config
if not exist "%CONFIG_FILE%" (
    call :print_error "Configuration file not found: %CONFIG_FILE%"
    call :print_status "Run with --setup to create a configuration file"
    exit /b 1
)

REM Basic JSON validation
python -c "
import json
try:
    with open('%CONFIG_FILE%', 'r') as f:
        config = json.load(f)
    print('✓ Configuration file is valid JSON')
except Exception as e:
    print(f'✗ Configuration error: {e}')
    exit(1)
" >nul
if errorlevel 1 (
    call :print_error "Invalid configuration file"
    exit /b 1
)
goto :eof

REM Function to run pilot validation
:run_validation
call :print_status "Starting EuroCoinBillCollector Pilot Validation..."
call :print_status "Configuration: %CONFIG_FILE%"

if "%DRY_RUN%"=="true" (
    call :print_warning "Running in DRY RUN mode - no emails will be sent"
)

REM Build command
set CMD=python pilot_validation.py --config %CONFIG_FILE%

if "%DRY_RUN%"=="true" (
    set CMD=!CMD! --dry-run
)

if "%VERBOSE%"=="true" (
    set CMD=!CMD! --verbose
)

REM Run validation
call :print_status "Executing: !CMD!"
echo.

!CMD!
if errorlevel 1 (
    call :print_error "Pilot validation failed"
    exit /b 1
)

call :print_success "Pilot validation completed successfully"
echo.
call :print_status "Generated files:"
if exist pilot_validation_report_*.json (
    for /f %%i in ('dir /b /o-d pilot_validation_report_*.json') do (
        echo %%i
        goto :break1
    )
    :break1
)
if exist "data\pilot_*.db" dir "data\pilot_*.db" /b 2>nul
if exist "pilot_validation.log" dir "pilot_validation.log" /b 2>nul
goto :eof

REM Parse command line arguments
:parse_args
if "%~1"=="" goto :main_execution

if "%~1"=="--config" (
    set CONFIG_FILE=%~2
    shift
    shift
    goto :parse_args
)

if "%~1"=="--dry-run" (
    set DRY_RUN=true
    shift
    goto :parse_args
)

if "%~1"=="--verbose" (
    set VERBOSE=true
    shift
    goto :parse_args
)

if "%~1"=="--setup" (
    call :setup_environment
    exit /b 0
)

if "%~1"=="--clean" (
    call :cleanup_files
    exit /b 0
)

if "%~1"=="--report" (
    call :show_report
    exit /b 0
)

if "%~1"=="--help" (
    call :show_usage
    exit /b 0
)

call :print_error "Unknown option: %~1"
call :show_usage
exit /b 1

REM Main execution
:main_execution
call :print_status "EuroCoinBillCollector Pilot Validation Runner"
call :print_status "Step 15: Pilot Launch & Iterative Improvement"
echo.

REM Validate configuration
call :validate_config
if errorlevel 1 exit /b 1

REM Run the validation
call :run_validation
if errorlevel 1 exit /b 1

call :print_success "Pilot validation process completed!"
call :print_status "Review the generated report and check GitHub issues for Sprint 2 planning"

REM Start with argument parsing
call :parse_args %*

