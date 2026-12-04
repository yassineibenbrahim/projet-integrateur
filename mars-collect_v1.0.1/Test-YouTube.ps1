[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Video,
    [ValidateRange(1, 10000)]
    [int]$MaxComments = 20,
    [switch]$NoTranscript
)

$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not $Video) {
        $Video = Read-Host 'Lien YouTube ou ID de la video'
    }
    $Video = $Video.Trim()
    $videoId = $Video
    if ($Video -match '^https?://(?:(?:www|m)\.)?youtube\.com/watch\?(?:[^#]*&)?v=([\w-]{11})(?:[&#]|$)') {
        $videoId = $Matches[1]
    } elseif ($Video -match '^https?://(?:youtu\.be/|(?:(?:www|m)\.)?youtube\.com/(?:shorts|live)/)([\w-]{11})(?:[/?#]|$)') {
        $videoId = $Matches[1]
    }
    if ($videoId -cnotmatch '^[A-Za-z0-9_-]{11}$') {
        throw 'Entrez un ID YouTube de 11 caracteres ou un lien watch, youtu.be, shorts ou live.'
    }

    $python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Impossible de creer .venv.' }
    }
    $importCheck = 'import mars_collect.cli, httpx'
    $extras = '.[transcripts]'
    if (-not $NoTranscript) {
        $importCheck += ', youtube_transcript_api'
    } else {
        $extras = '.'
    }
    & $python -c "try:`n $importCheck`nexcept ImportError:`n raise SystemExit(1)"
    if ($LASTEXITCODE -ne 0) {
        & $python -m pip install -e $extras
        if ($LASTEXITCODE -ne 0) { throw "Echec de l'installation du collecteur." }
    }

    if (-not $env:YOUTUBE_API_KEY) {
        $env:YOUTUBE_API_KEY = [System.Net.NetworkCredential]::new(
            '', (Read-Host 'Cle YouTube Data API v3' -AsSecureString)
        ).Password
        if (-not $env:YOUTUBE_API_KEY) { throw 'Cle API vide.' }
    }
    $previousSalt = $env:MARS_ANONYMIZATION_SALT
    try {
        if (-not $previousSalt) {
            $env:MARS_ANONYMIZATION_SALT = [guid]::NewGuid().ToString('N')
        }
        $runSuffix = [guid]::NewGuid().ToString('N').Substring(0, 8)
        $outDir = "data/youtube_pilot_$(Get-Date -Format 'yyyyMMdd_HHmmss')_$runSuffix"
        $configPath = Join-Path $outDir 'pilot.json'
        $collectors = [ordered]@{
            youtube_api = @{
                api_key_env = 'YOUTUBE_API_KEY'
                max_comments = $MaxComments
                include_replies = $true
                quota_budget = 100
            }
        }
        if (-not $NoTranscript) {
            $collectors.youtube_transcript = @{
                languages = @('fr', 'en')
                allow_generated = $true
            }
        }
        $config = @{
            output_dir = $outDir
            sources = @(@{ platform = 'youtube'; targets = @($videoId); collectors = $collectors })
        }
        New-Item -ItemType Directory -Path $outDir | Out-Null
        $config | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $configPath -Encoding ascii
        Write-Host "Dossier de sortie : $(Join-Path $PSScriptRoot $outDir)"
        & $python -m mars_collect run --config $configPath
        if ($LASTEXITCODE -ne 0) { throw "Le collecteur a quitte avec le code $LASTEXITCODE." }
    } finally {
        $env:MARS_ANONYMIZATION_SALT = $previousSalt
    }
} finally {
    Pop-Location
}
