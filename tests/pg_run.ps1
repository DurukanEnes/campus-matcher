<#
.SYNOPSIS
  WBS-10.2b: runs the tests on a disposable PostgreSQL 16 (Windows / PowerShell).

.DESCRIPTION
  Starts a throwaway container (data in memory, only on 127.0.0.1) with TWO separate
  databases, both marked as disposable:
    cm_mig_run  migration tests   (MIGRATION_TEST_DATABASE_URL)
    cm_it_run   integration + e2e (TEST_DATABASE_URL)
  then runs: 1. the default SQLite suite, 2. the migration tests, 3. integration + e2e on
  PostgreSQL, and removes the container. It never touches the docker-compose database
  (port 5432), staging, or production. It clears DATABASE_URL, STAGING_* and PG* variables for
  the test processes, refuses a remote Docker context, and never removes a container that
  already existed (it removes only the one it started itself).
  Results (JUnit XML, logs, environment.txt) go to -OutDir.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tests\pg_run.ps1
  powershell -ExecutionPolicy Bypass -File tests\pg_run.ps1 -Suite migration -Keep
#>
[CmdletBinding()]
param(
    [ValidateSet('all', 'sqlite', 'migration', 'integration')] [string]$Suite = 'all',
    [int]$Port = 55432,
    [string]$Container = 'cm-it-pg',
    [string]$OutDir = (Join-Path $env:TEMP 'cm-pg-results'),
    [switch]$Keep
)

$ErrorActionPreference = 'Stop'
$Marker = 'campusmatcher-disposable-test-database'   # must equal MARKER in tests/pg_support.py
$Image = 'postgres:16-alpine'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { $Python = 'python' }

if ($Port -eq 5432) { throw 'Port 5432 is the development database. Use another port.' }
# The tests must never inherit a real URL: clear the application and test URLs, every
# STAGING_* variable (the staging suite stays skipped), and libpq's PG* connection variables.
foreach ($name in 'DATABASE_URL', 'TEST_DATABASE_URL', 'MIGRATION_TEST_DATABASE_URL') {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
Get-ChildItem Env: | Where-Object { $_.Name -like 'STAGING_*' -or $_.Name -match '^PG(HOST|HOSTADDR|PORT|DATABASE|USER|PASSWORD|SERVICE|SERVICEFILE|PASSFILE|OPTIONS|SSLMODE)$' } |
    ForEach-Object { Remove-Item "Env:$($_.Name)" }

# Docker must be this machine's own engine: a remote context or DOCKER_HOST would run the
# throwaway database (and its credentials) somewhere else.
function Assert-LocalDocker {
    $hostVariable = $env:DOCKER_HOST
    if ($hostVariable -and $hostVariable -notmatch '^(npipe|unix)://') {
        throw "DOCKER_HOST points to a remote engine ($hostVariable). Refusing to run."
    }
    $context = (docker context show).Trim()
    $endpoint = (docker context inspect $context --format '{{.Endpoints.docker.Host}}').Trim()
    if ($endpoint -notmatch '^(npipe|unix)://') {
        throw "Docker context '$context' uses a remote endpoint ($endpoint). Refusing to run."
    }
}
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
Set-Location $Root

function Invoke-Pytest([string]$Label, [string[]]$PytestArgs) {
    Write-Host "`n=== $Label ===" -ForegroundColor Cyan
    # Out-Host keeps the log out of the function's output, so the caller receives only the code.
    $log = "$OutDir\$Label.log"
    Set-Content -Path $log -Value '' -Encoding UTF8
    & $Python -m pytest @PytestArgs "--junitxml=$OutDir\$Label.xml" -p no:cacheprovider 2>&1 |
        Out-String -Stream | ForEach-Object { Add-Content -Path $log -Value $_ -Encoding UTF8; $_ } | Out-Host
    $exitCode = $LASTEXITCODE
    return [int]$exitCode
}

$codes = [ordered]@{}
$started = $false
try {
    if ($Suite -in 'all', 'migration', 'integration') {
        Assert-LocalDocker
        $existing = docker ps -a --filter "name=^/$Container$" --format '{{.Names}}'
        if ($existing) {
            throw "A container named '$Container' already exists. It is NOT removed automatically: inspect it and run 'docker rm -f $Container' yourself, or pass -Container with another name."
        }
        docker run -d --name $Container --label campusmatcher.disposable=true `
            -e POSTGRES_USER=cm_it -e POSTGRES_PASSWORD=cm_it -e POSTGRES_DB=postgres `
            -p "127.0.0.1:${Port}:5432" --tmpfs /var/lib/postgresql/data $Image | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'docker run failed (is the port in use?)' }
        $started = $true
        for ($i = 0; $i -lt 60; $i++) {
            docker exec $Container pg_isready -U cm_it -d postgres *> $null
            if ($LASTEXITCODE -eq 0) { break }
            Start-Sleep -Seconds 1
        }
        if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL did not become ready.' }
        foreach ($db in 'cm_mig_run', 'cm_it_run') {
            docker exec $Container psql -U cm_it -d postgres -v ON_ERROR_STOP=1 `
                -c "CREATE DATABASE $db" -c "COMMENT ON DATABASE $db IS '$Marker'" | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "Could not create $db" }
        }
    }

    # 127.0.0.1, not localhost: "localhost" tries IPv6 first and every connection then waits ~8 s.
    $migrationUrl = "postgresql://cm_it:cm_it@127.0.0.1:$Port/cm_mig_run"
    $integrationUrl = "postgresql://cm_it:cm_it@127.0.0.1:$Port/cm_it_run"

    @(
        "date:      $(Get-Date -Format o)"
        "git:       $(git rev-parse HEAD) (branch $(git branch --show-current))"
        "git dirty: $(@(git status --porcelain).Count) changed paths"
        "python:    $(& $Python --version)"
        "docker:    $(docker --version)"
        "image:     $Image  $(docker image inspect $Image --format '{{.Id}}' 2>$null)"
        "alembic:   heads = $(& $Python -c "from alembic.config import Config; from alembic.script import ScriptDirectory; print(ScriptDirectory.from_config(Config('alembic.ini')).get_heads())")"
    ) | Set-Content "$OutDir\environment.txt"
    if ($started) { "postgres:  $(docker exec $Container psql -U cm_it -d postgres -tAc 'select version()')" | Add-Content "$OutDir\environment.txt" }

    if ($Suite -in 'all', 'sqlite') {
        $codes['sqlite-baseline'] = Invoke-Pytest 'sqlite-baseline' @('-q', '-rxs')
    }
    if ($Suite -in 'all', 'migration') {
        $env:MIGRATION_TEST_DATABASE_URL = $migrationUrl
        $codes['pg-migration'] = Invoke-Pytest 'pg-migration' @(
            'tests/integration/test_postgresql_migration.py',
            'tests/integration/test_postgresql_migration_head.py', '-q', '-rxs')
        Remove-Item Env:MIGRATION_TEST_DATABASE_URL
    }
    if ($Suite -in 'all', 'integration') {
        $env:TEST_DATABASE_URL = $integrationUrl
        $codes['pg-integration-e2e'] = Invoke-Pytest 'pg-integration-e2e' @('tests/integration', 'tests/e2e', '-q', '-rxs')
        Remove-Item Env:TEST_DATABASE_URL
    }
}
finally {
    # Only the container this run created is removed, never one that existed before.
    if ($started -and -not $Keep) { docker rm -f $Container | Out-Null; Write-Host "Container $Container removed." }
    elseif ($started) { Write-Host "Container $Container kept (-Keep). Remove it with: docker rm -f $Container" }
}

Write-Host "`nResults in $OutDir" -ForegroundColor Cyan
$codes.GetEnumerator() | ForEach-Object { Write-Host ("{0,-22} exit {1}" -f $_.Key, $_.Value) }
if (($codes.Values | Where-Object { $_ -ne 0 })) { exit 1 }
