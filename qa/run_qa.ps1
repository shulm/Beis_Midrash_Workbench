param(
    [string]$BackendUrl = "http://127.0.0.1:8011",
    [string]$FrontendUrl = "http://127.0.0.1:5177",
    [switch]$SkipServers
)

$ErrorActionPreference = "Continue"
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$QaRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ReportPath = Join-Path $QaRoot "QA_REPORT.md"
$BackendOutLog = Join-Path $QaRoot "backend.qa.out.log"
$BackendErrLog = Join-Path $QaRoot "backend.qa.err.log"
$FrontendOutLog = Join-Path $QaRoot "frontend.qa.out.log"
$FrontendErrLog = Join-Path $QaRoot "frontend.qa.err.log"

$StartedProcesses = @()
$StepResults = @()
$PreflightWarnings = New-Object System.Collections.Generic.List[string]
$PreflightErrors = New-Object System.Collections.Generic.List[string]
$StartupError = $null
$HealthSample = $null
$HealthError = $null
$SearchSample = $null
$SearchError = $null
$LinksSample = $null
$LinksError = $null
$LinkSourceBreakdown = $null
$LinkSourceBreakdownError = $null
$ProjectRoot = $null
$FrontendRoot = $null
$Python = $null
$NpmCmd = $null
$NpxCmd = $null
$BackendUri = $null
$FrontendUri = $null
$BackendBaseUrl = $BackendUrl.TrimEnd("/")
$FrontendBaseUrl = $FrontendUrl.TrimEnd("/")

function Add-StepResult {
    param(
        [string]$Name,
        [int]$ExitCode,
        [string]$Output
    )
    $script:StepResults += [pscustomobject]@{
        Name = $Name
        ExitCode = $ExitCode
        Output = $Output
    }
}

function ConvertTo-QaUri {
    param(
        [string]$Name,
        [string]$Value
    )
    try {
        $uri = [Uri]$Value
        if (-not $uri.IsAbsoluteUri -or ($uri.Scheme -notin @("http", "https"))) {
            throw "$Name must be an absolute http/https URL: $Value"
        }
        if ($uri.Port -lt 1) {
            throw "$Name must include or imply a valid port: $Value"
        }
        return $uri
    } catch {
        $script:PreflightErrors.Add($_.Exception.Message)
        return $null
    }
}

function Get-BaseUrl {
    param([Uri]$Uri)
    if ($Uri.IsDefaultPort) {
        return "$($Uri.Scheme)://$($Uri.Host)"
    }
    return "$($Uri.Scheme)://$($Uri.Host):$($Uri.Port)"
}

function Resolve-Tool {
    param([string]$Name)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    return $null
}

function Stop-ProcessTree {
    param([int]$ProcessId)
    try {
        $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
        foreach ($child in $children) {
            Stop-ProcessTree -ProcessId ([int]$child.ProcessId)
        }
        $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
        if ($process) {
            Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
        }
    } catch {
    }
}

function Invoke-Preflight {
    $projectCandidate = Join-Path $QaRoot ".."
    if (Test-Path -LiteralPath $projectCandidate) {
        $script:ProjectRoot = (Resolve-Path -LiteralPath $projectCandidate).Path
    } else {
        $script:PreflightErrors.Add("Project root does not exist: $projectCandidate")
        return
    }

    $script:FrontendRoot = Join-Path $ProjectRoot "frontend"
    if (-not (Test-Path -LiteralPath $FrontendRoot)) {
        $script:PreflightErrors.Add("Frontend folder does not exist: $FrontendRoot")
    }

    $packageJson = Join-Path $FrontendRoot "package.json"
    if (-not (Test-Path -LiteralPath $packageJson)) {
        $script:PreflightErrors.Add("package.json does not exist: $packageJson")
    }

    $venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPython) {
        $script:Python = $venvPython
    } else {
        $fallbackPython = Resolve-Tool "python"
        if ($fallbackPython) {
            $script:Python = $fallbackPython
            $script:PreflightWarnings.Add(".venv python missing; using fallback python: $fallbackPython")
        } else {
            $script:PreflightErrors.Add(".venv python missing and fallback python was not found")
        }
    }

    $script:NpmCmd = Resolve-Tool "npm.cmd"
    if (-not $NpmCmd) {
        $script:PreflightErrors.Add("npm.cmd was not found on PATH")
    }

    $script:NpxCmd = Resolve-Tool "npx.cmd"
    if (-not $NpxCmd) {
        $script:PreflightErrors.Add("npx.cmd was not found on PATH")
    }

    $nodeModules = Join-Path $FrontendRoot "node_modules"
    if (-not (Test-Path -LiteralPath $nodeModules)) {
        $script:PreflightWarnings.Add("frontend\node_modules is missing; frontend build or Playwright may fail")
        $script:PreflightWarnings.Add("Install frontend dependencies with: cd frontend; npm install")
    }

    $playwrightPackage = Join-Path $FrontendRoot "node_modules\@playwright\test"
    if (-not (Test-Path -LiteralPath $playwrightPackage)) {
        $script:PreflightWarnings.Add("@playwright/test is missing from node_modules; install with: cd frontend; npm install")
    }

    $playwrightCmd = Join-Path $FrontendRoot "node_modules\.bin\playwright.cmd"
    if (-not (Test-Path -LiteralPath $playwrightCmd)) {
        $script:PreflightWarnings.Add("local Playwright executable is missing; install with: cd frontend; npm install")
    }

    $browserRoot = if ($env:PLAYWRIGHT_BROWSERS_PATH) { $env:PLAYWRIGHT_BROWSERS_PATH } else { Join-Path $env:LOCALAPPDATA "ms-playwright" }
    $hasChromium = $false
    if (Test-Path -LiteralPath $browserRoot) {
        $chromium = Get-ChildItem -LiteralPath $browserRoot -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -like "chromium-*" -or $_.Name -like "chromium_headless_shell-*" } |
            Select-Object -First 1
        if ($chromium) {
            $hasChromium = $true
        }
    }
    if (-not $hasChromium) {
        $script:PreflightWarnings.Add("Playwright Chromium browser is missing; install with: cd frontend; npx playwright install chromium")
    }

    $dbPath = Join-Path $ProjectRoot "data\workbench.sqlite"
    if (-not (Test-Path -LiteralPath $dbPath)) {
        $script:PreflightWarnings.Add("data\workbench.sqlite is missing; API checks may fail")
    }

    if ($Python) {
        $httpxCheck = & $Python -c "import httpx" 2>&1
        if ($LASTEXITCODE -ne 0) {
            $script:PreflightWarnings.Add("Python package httpx is missing; install backend requirements with: .\.venv\Scripts\python -m pip install -r requirements.txt")
        }
    }

    $script:BackendUri = ConvertTo-QaUri "BackendUrl" $BackendUrl
    $script:FrontendUri = ConvertTo-QaUri "FrontendUrl" $FrontendUrl
    if ($BackendUri) {
        $script:BackendBaseUrl = Get-BaseUrl $BackendUri
    }
    if ($FrontendUri) {
        $script:FrontendBaseUrl = Get-BaseUrl $FrontendUri
    }
}

function Test-Http2xx {
    param([string]$Url)
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return ($response.StatusCode -ge 200 -and $response.StatusCode -le 299)
    } catch {
        return $false
    }
}

function Wait-Http2xx {
    param([string]$Url, [int]$Seconds = 60)
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Http2xx $Url) {
            return $true
        }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Start-Servers-If-Needed {
    $backendHealthUrl = "$BackendBaseUrl/api/health"

    if ($SkipServers) {
        if (-not (Wait-Http2xx $backendHealthUrl 5)) {
            throw "SkipServers requested, but backend is not healthy with HTTP 2xx at $backendHealthUrl"
        }
        if (-not (Wait-Http2xx $FrontendBaseUrl 5)) {
            throw "SkipServers requested, but frontend is not available with HTTP 2xx at $FrontendBaseUrl"
        }
        return
    }

    if (-not (Test-Http2xx $backendHealthUrl)) {
        $backend = Start-Process -FilePath $Python `
            -ArgumentList @(
                "-m", "uvicorn", "backend.app.main:app",
                "--host", $BackendUri.Host,
                "--port", [string]$BackendUri.Port
            ) `
            -WorkingDirectory $ProjectRoot `
            -RedirectStandardOutput $BackendOutLog `
            -RedirectStandardError $BackendErrLog `
            -WindowStyle Hidden `
            -PassThru
        $script:StartedProcesses += $backend
    }
    if (-not (Wait-Http2xx $backendHealthUrl 60)) {
        throw "Backend did not become healthy with HTTP 2xx at $backendHealthUrl"
    }

    if (-not (Test-Http2xx $FrontendBaseUrl)) {
        $frontend = Start-Process -FilePath $NpmCmd `
            -ArgumentList @(
                "run", "dev", "--",
                "--host", $FrontendUri.Host,
                "--port", [string]$FrontendUri.Port
            ) `
            -WorkingDirectory $FrontendRoot `
            -RedirectStandardOutput $FrontendOutLog `
            -RedirectStandardError $FrontendErrLog `
            -WindowStyle Hidden `
            -PassThru
        $script:StartedProcesses += $frontend
    }
    if (-not (Wait-Http2xx $FrontendBaseUrl 60)) {
        throw "Frontend did not become available with HTTP 2xx at $FrontendBaseUrl"
    }
}

function Invoke-QaCommand {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string]$Command,
        [string[]]$Arguments
    )
    Push-Location $WorkingDirectory
    try {
        $output = & $Command @Arguments 2>&1
        $exitCode = if ($null -eq $LASTEXITCODE) { 0 } else { $LASTEXITCODE }
    } catch {
        $output = $_ | Out-String
        $exitCode = 1
    } finally {
        Pop-Location
    }
    Add-StepResult -Name $Name -ExitCode $exitCode -Output ($output | Out-String)
}

function Short-Json {
    param($Value, [int]$Depth = 6)
    if ($null -eq $Value) {
        return "null"
    }
    return ($Value | ConvertTo-Json -Depth $Depth)
}

function Get-PropValue {
    param($Value, [string]$Name)
    if ($null -eq $Value) {
        return $null
    }
    $prop = $Value.PSObject.Properties[$Name]
    if ($prop) {
        return $prop.Value
    }
    return $null
}

function Invoke-Sample {
    param([string]$Url)
    try {
        $data = Invoke-RestMethod -Uri $Url -TimeoutSec 20
        return [pscustomobject]@{ Ok = $true; Data = $data; Error = $null }
    } catch {
        return [pscustomobject]@{ Ok = $false; Data = $null; Error = ($_ | Out-String).Trim() }
    }
}

function Normalize-SearchSample {
    param($Raw)
    try {
        $items = @()
        $resultsProp = Get-PropValue $Raw "results"
        if ($null -ne $resultsProp) {
            $items = @($resultsProp)
        } else {
            $items = @($Raw)
        }
        return @($items | Select-Object -First 3 | ForEach-Object {
            [pscustomobject]@{
                ref = Get-PropValue $_ "ref"
                work_title = Get-PropValue $_ "work_title"
            }
        })
    } catch {
        return [pscustomobject]@{ error = "Could not normalize search sample"; detail = ($_ | Out-String).Trim() }
    }
}

function Normalize-LinksSample {
    param($Raw)
    try {
        $linksProp = Get-PropValue $Raw "links"
        $links = if ($null -ne $linksProp) { @($linksProp) } else { @($Raw) }
        $countProp = Get-PropValue $Raw "count"
        $count = if ($null -ne $countProp) { $countProp } else { @($links).Count }
        return [pscustomobject]@{
            ref = Get-PropValue $Raw "ref"
            count = $count
            links = @($links | Select-Object -First 5 | ForEach-Object {
                [pscustomobject]@{
                    other_ref = Get-PropValue $_ "other_ref"
                    status = Get-PropValue $_ "status"
                    link_type = Get-PropValue $_ "link_type"
                }
            })
        }
    } catch {
        return [pscustomobject]@{ error = "Could not normalize links sample"; detail = ($_ | Out-String).Trim() }
    }
}

function Get-LinkSourceBreakdown {
    if (-not $ProjectRoot -or -not $Python) {
        return [pscustomobject]@{ Ok = $false; Data = $null; Error = "Project root or python is unavailable" }
    }
    $dbPath = Join-Path $ProjectRoot "data\workbench.sqlite"
    $script = "import json, sqlite3, sys; from pathlib import Path; db_path = Path(sys.argv[1]); statuses = ['sefaria_original', 'structural', 'citation_candidate', 'ai_candidate', 'approved', 'rejected']; assert db_path.exists(), f'database not found: {db_path}'; conn = sqlite3.connect(db_path); rows = dict(conn.execute('SELECT status, COUNT(*) FROM links GROUP BY status').fetchall()); conn.close(); print(json.dumps({status: int(rows.get(status, 0)) for status in statuses}, ensure_ascii=False))"
    try {
        $output = & $Python -c $script $dbPath 2>&1
        if ($LASTEXITCODE -ne 0) {
            return [pscustomobject]@{ Ok = $false; Data = $null; Error = ($output | Out-String).Trim() }
        }
        $data = ($output | Out-String).Trim() | ConvertFrom-Json
        return [pscustomobject]@{ Ok = $true; Data = $data; Error = $null }
    } catch {
        return [pscustomobject]@{ Ok = $false; Data = $null; Error = ($_ | Out-String).Trim() }
    }
}

function Get-LogTail {
    param([string]$Path, [int]$Lines = 80)
    if (Test-Path -LiteralPath $Path) {
        $tail = Get-Content -LiteralPath $Path -Tail $Lines -ErrorAction SilentlyContinue
        if ($tail) {
            return ($tail | Out-String).TrimEnd()
        }
        return ""
    }
    return "Log file not found: $Path"
}

function Add-JsonSection {
    param(
        [System.Collections.Generic.List[string]]$Lines,
        [string]$Title,
        $Value,
        [string]$ErrorText = $null,
        [int]$Depth = 6
    )
    $Lines.Add("## $Title")
    $Lines.Add("")
    if ($ErrorText) {
        $Lines.Add("Collection error:")
        $Lines.Add("")
        $Lines.Add('```text')
        $Lines.Add($ErrorText)
        $Lines.Add('```')
    } elseif ($null -ne $Value) {
        $Lines.Add('```json')
        $Lines.Add((Short-Json $Value $Depth))
        $Lines.Add('```')
    } else {
        $Lines.Add("No sample was collected.")
    }
    $Lines.Add("")
}

function Write-QaReport {
    param([bool]$OverallPass)
    $lines = New-Object System.Collections.Generic.List[string]
    $overallText = if ($OverallPass) { "PASS" } else { "FAIL" }
    $projectDisplay = if ($ProjectRoot) { $ProjectRoot } else { "unresolved" }
    $frontendDisplay = if ($FrontendRoot) { $FrontendRoot } else { "unresolved" }
    $lines.Add("# QA Report")
    $lines.Add("")
    $lines.Add("- Generated: $(Get-Date -Format o)")
    $lines.Add("- Overall: $overallText")
    $lines.Add("- Project: $projectDisplay")
    $lines.Add("- Frontend root: $frontendDisplay")
    $lines.Add("- Backend URL: $BackendBaseUrl")
    $lines.Add("- Frontend URL: $FrontendBaseUrl")
    $lines.Add("- SkipServers: $SkipServers")
    $lines.Add("- Backend stdout log: $BackendOutLog")
    $lines.Add("- Backend stderr log: $BackendErrLog")
    $lines.Add("- Frontend stdout log: $FrontendOutLog")
    $lines.Add("- Frontend stderr log: $FrontendErrLog")
    $lines.Add("")

    $lines.Add("## Preflight")
    $lines.Add("")
    if ($PreflightErrors.Count -eq 0 -and $PreflightWarnings.Count -eq 0) {
        $lines.Add("No preflight warnings or errors.")
    } else {
        foreach ($errorText in $PreflightErrors) {
            $lines.Add("- FAIL: $errorText")
        }
        foreach ($warningText in $PreflightWarnings) {
            $lines.Add("- WARN: $warningText")
        }
    }
    $lines.Add("")

    if ($StartupError) {
        $lines.Add("## Startup Error")
        $lines.Add("")
        $lines.Add('```text')
        $lines.Add($StartupError.Trim())
        $lines.Add('```')
        $lines.Add("")
    }

    Add-JsonSection -Lines $lines -Title "Database Health" -Value $HealthSample -ErrorText $HealthError -Depth 6
    Add-JsonSection -Lines $lines -Title "Sample Search" -Value $SearchSample -ErrorText $SearchError -Depth 6
    Add-JsonSection -Lines $lines -Title "Sample Links" -Value $LinksSample -ErrorText $LinksError -Depth 7
    Add-JsonSection -Lines $lines -Title "Link Source Breakdown" -Value $LinkSourceBreakdown -ErrorText $LinkSourceBreakdownError -Depth 4

    $lines.Add("## Steps")
    $lines.Add("")
    if ($StepResults.Count -eq 0) {
        $lines.Add("No command steps were run.")
        $lines.Add("")
    }
    foreach ($result in $StepResults) {
        $status = if ($result.ExitCode -eq 0) { "PASS" } else { "FAIL" }
        $lines.Add("### $($result.Name): $status")
        $lines.Add("")
        $lines.Add("- Exit code: $($result.ExitCode)")
        $lines.Add("")
        $lines.Add('```text')
        $lines.Add(($result.Output.Trim()))
        $lines.Add('```')
        $lines.Add("")
    }

    if (-not $OverallPass) {
        $lines.Add("## Error Log Tails")
        $lines.Add("")
        $lines.Add("### Backend stderr last 80 lines")
        $lines.Add("")
        $lines.Add('```text')
        $lines.Add((Get-LogTail $BackendErrLog 80))
        $lines.Add('```')
        $lines.Add("")
        $lines.Add("### Frontend stderr last 80 lines")
        $lines.Add("")
        $lines.Add('```text')
        $lines.Add((Get-LogTail $FrontendErrLog 80))
        $lines.Add('```')
        $lines.Add("")
    }

    Set-Content -LiteralPath $ReportPath -Value $lines -Encoding utf8
}

$overallPass = $true

try {
    Invoke-Preflight
    if ($PreflightErrors.Count -gt 0) {
        throw "Preflight failed; see QA_REPORT.md for details."
    }

    Start-Servers-If-Needed

    $healthResult = Invoke-Sample "$BackendBaseUrl/api/health"
    if ($healthResult.Ok) {
        $HealthSample = $healthResult.Data
    } else {
        $HealthError = $healthResult.Error
        $overallPass = $false
    }

    $searchResult = Invoke-Sample "$BackendBaseUrl/api/search?q=$([uri]::EscapeDataString('שמע'))&limit=3"
    if ($searchResult.Ok) {
        $SearchSample = Normalize-SearchSample $searchResult.Data
    } else {
        $SearchError = $searchResult.Error
        $overallPass = $false
    }

    $linksResult = Invoke-Sample "$BackendBaseUrl/api/links?ref=$([uri]::EscapeDataString('Shulchan Arukh, Orach Chayim 1:1'))&limit=5"
    if ($linksResult.Ok) {
        $LinksSample = Normalize-LinksSample $linksResult.Data
    } else {
        $LinksError = $linksResult.Error
        $overallPass = $false
    }

    $breakdownResult = Get-LinkSourceBreakdown
    if ($breakdownResult.Ok) {
        $LinkSourceBreakdown = $breakdownResult.Data
    } else {
        $LinkSourceBreakdownError = $breakdownResult.Error
        $overallPass = $false
    }

    Invoke-QaCommand -Name "Backend pytest" -WorkingDirectory $ProjectRoot -Command $Python -Arguments @("-m", "pytest")
    Invoke-QaCommand -Name "Frontend build" -WorkingDirectory $FrontendRoot -Command $NpmCmd -Arguments @("run", "build")

    $localPlaywright = Join-Path $FrontendRoot "node_modules\.bin\playwright.cmd"
    if (Test-Path -LiteralPath $localPlaywright) {
        Invoke-QaCommand -Name "Playwright E2E" -WorkingDirectory $FrontendRoot -Command $NpxCmd -Arguments @("--no-install", "playwright", "test")
    } else {
        Add-StepResult `
            -Name "Playwright E2E" `
            -ExitCode 1 `
            -Output "Local Playwright executable is missing: $localPlaywright`nRun npm install and npx playwright install chromium before executing E2E tests."
    }
} catch {
    $StartupError = ($_ | Out-String).Trim()
    $overallPass = $false
} finally {
    foreach ($process in $StartedProcesses) {
        try {
            if ($process) {
                Stop-ProcessTree -ProcessId ([int]$process.Id)
            }
        } catch {
        }
    }
}

foreach ($result in $StepResults) {
    if ($result.ExitCode -ne 0) {
        $overallPass = $false
    }
}

Write-QaReport -OverallPass $overallPass

Write-Host "QA report written to $ReportPath"
Write-Host "Overall: $(if ($overallPass) { 'PASS' } else { 'FAIL' })"

if (-not $overallPass) {
    exit 1
}
