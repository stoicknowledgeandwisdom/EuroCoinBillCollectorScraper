# Euro Coin Bill Collector Scraper Documentation Tools
# PowerShell wrapper for Windows systems

param(
    [Parameter(Position=0)]
    [ValidateSet("serve", "build", "deploy", "install", "validate")]
    [string]$Command = "serve",
    
    [int]$Port = 8000,
    [string]$Host = "127.0.0.1",
    [switch]$NoBrowser,
    [switch]$NoClean,
    [switch]$Help
)

$ErrorActionPreference = "Stop"

function Write-ColorOutput {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    Write-Host $Message -ForegroundColor $Color
}

function Show-Help {
    Write-ColorOutput "Euro Coin Bill Collector Scraper Documentation Tools" "Cyan"
    Write-ColorOutput ""
    Write-ColorOutput "USAGE:" "Yellow"
    Write-ColorOutput "  .\scripts\serve-docs.ps1 [COMMAND] [OPTIONS]"
    Write-ColorOutput ""
    Write-ColorOutput "COMMANDS:" "Yellow"
    Write-ColorOutput "  serve      Serve documentation locally (default)"
    Write-ColorOutput "  build      Build static documentation"
    Write-ColorOutput "  deploy     Deploy documentation to GitHub Pages"
    Write-ColorOutput "  install    Install documentation dependencies"
    Write-ColorOutput "  validate   Validate documentation"
    Write-ColorOutput ""
    Write-ColorOutput "OPTIONS:" "Yellow"
    Write-ColorOutput "  -Port <int>      Port to serve on (default: 8000)"
    Write-ColorOutput "  -Host <string>   Host to bind to (default: 127.0.0.1)"
    Write-ColorOutput "  -NoBrowser       Don't open browser automatically"
    Write-ColorOutput "  -NoClean         Don't clean output directory"
    Write-ColorOutput "  -Help           Show this help message"
    Write-ColorOutput ""
    Write-ColorOutput "EXAMPLES:" "Yellow"
    Write-ColorOutput "  .\scripts\serve-docs.ps1 serve"
    Write-ColorOutput "  .\scripts\serve-docs.ps1 serve -Port 8080"
    Write-ColorOutput "  .\scripts\serve-docs.ps1 build"
    Write-ColorOutput "  .\scripts\serve-docs.ps1 install"
}

function Test-PythonInstalled {
    try {
        $version = python --version 2>$null
        if ($version) {
            Write-ColorOutput "✅ Python found: $version" "Green"
            return $true
        }
    }
    catch {
        Write-ColorOutput "❌ Python not found" "Red"
        Write-ColorOutput "💡 Please install Python 3.11+ from https://python.org" "Yellow"
        return $false
    }
}

function Test-InProjectRoot {
    if (-not (Test-Path "mkdocs.yml")) {
        Write-ColorOutput "❌ Not in project root (mkdocs.yml not found)" "Red"
        Write-ColorOutput "💡 Please run this script from the project root directory" "Yellow"
        return $false
    }
    return $true
}

function Invoke-PythonScript {
    param([string]$Arguments)
    
    $scriptPath = "scripts\serve-docs.py"
    if (-not (Test-Path $scriptPath)) {
        Write-ColorOutput "❌ Python script not found: $scriptPath" "Red"
        return $false
    }
    
    try {
        Write-ColorOutput "🔧 Running: python $scriptPath $Arguments" "Cyan"
        python $scriptPath $Arguments.Split(' ')
        return $LASTEXITCODE -eq 0
    }
    catch {
        Write-ColorOutput "❌ Failed to run Python script: $_" "Red"
        return $false
    }
}

# Main execution
try {
    if ($Help) {
        Show-Help
        exit 0
    }
    
    # Check prerequisites
    if (-not (Test-PythonInstalled)) {
        exit 1
    }
    
    if (-not (Test-InProjectRoot)) {
        exit 1
    }
    
    # Build arguments for Python script
    $arguments = $Command
    
    switch ($Command) {
        "serve" {
            $arguments += " --port $Port --host $Host"
            if ($NoBrowser) {
                $arguments += " --no-browser"
            }
        }
        "build" {
            if ($NoClean) {
                $arguments += " --no-clean"
            }
        }
    }
    
    # Execute the Python script
    $success = Invoke-PythonScript $arguments
    
    if (-not $success) {
        Write-ColorOutput "❌ Command failed" "Red"
        exit 1
    }
    
    Write-ColorOutput "✅ Command completed successfully" "Green"
}
catch {
    Write-ColorOutput "❌ Unexpected error: $_" "Red"
    exit 1
}

