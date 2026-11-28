param(
    [Parameter(Mandatory)]
    [ValidateSet('Groq','Gemini','gpt-oss','groq-qwen')]
    [string]$Target,
    [switch]$Configure,
    [switch]$Resume,
    [switch]$ReleaseRag,
    [switch]$ServeApi,
    [switch]$Confirmation,
    [switch]$PolicyConflicts
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$directory = Join-Path $root '.runtime/hosted-benchmark'
$provider = if ($Target -ieq 'Gemini') { 'gemini' } else { 'groq' }
$path = Join-Path $directory "$provider.dpapi"

if ($Configure) {
    if ($Target -notin @('Groq','Gemini')) { throw 'Use Groq or Gemini to configure a key.' }
    $confirmation = Read-Host 'Confirm the provider account or project is on the free tier with no paid billing. Type FREE'
    if ($confirmation -cne 'FREE') { throw 'Free-tier confirmation required.' }
    $secret = Read-Host "Enter the $provider API key" -AsSecureString
    try {
        if ($secret.Length -eq 0) { throw 'The key is empty.' }
        New-Item -ItemType Directory -Force -Path $directory | Out-Null
        $secret | ConvertFrom-SecureString | Set-Content -LiteralPath $path -Encoding ASCII
        Write-Output "$provider key configured for this Windows user."
    } finally {
        $secret.Dispose()
    }
    exit 0
}

if ($Target -ieq 'Groq') { throw 'Select gpt-oss or groq-qwen for inference.' }
if (!(Test-Path -LiteralPath $path)) { throw "$provider key has not been configured." }
$variable = if ($provider -eq 'groq') { 'GROQ_API_KEY' } else { 'GEMINI_API_KEY' }
$secret = (Get-Content -Raw -LiteralPath $path).Trim() | ConvertTo-SecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
$previous = [Environment]::GetEnvironmentVariable($variable, 'Process')
try {
    [Environment]::SetEnvironmentVariable($variable, [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr), 'Process')
    $candidate = $Target.ToLowerInvariant()
    [string[]]$extra = if ($Resume) { @('--resume') } else { @() }
    if ($ReleaseRag -or $ServeApi -or $Confirmation -or $PolicyConflicts) {
        if ($provider -ne 'gemini') { throw 'This application command requires Gemini.' }
        $env:DOCUMIND_LLM_PROVIDER = 'gemini'
        $env:DOCUMIND_LLM_MODEL = 'gemini-3.1-flash-lite'
        $env:DOCUMIND_MODEL_CACHE = Join-Path $root '.runtime/models'
        $env:DOCUMIND_LLM_SPACING_SECONDS = '15'
        Push-Location -LiteralPath $root
        try {
            if ($ServeApi) {
                & (Join-Path $root '.venv/Scripts/python.exe') -m uvicorn documind.api:app --host 127.0.0.1 --port 8000
            } elseif ($PolicyConflicts) {
                & (Join-Path $root '.venv/Scripts/python.exe') -m evaluation.policy_conflicts
            } elseif ($Confirmation) {
                & (Join-Path $root '.venv/Scripts/python.exe') -m evaluation.reliability --mode reranked --fixture evaluation/gemini_confirmation_cases.json --work-dir .runtime/release-rag --output .runtime/release-rag/gemini-policy-confirmation.json --progress .runtime/release-rag/gemini-policy-confirmation.jsonl @extra
            } else {
                & (Join-Path $root '.venv/Scripts/python.exe') -m evaluation.reliability --mode reranked --fixture evaluation/release_heldout_cases.json --work-dir .runtime/release-rag --output .runtime/release-rag/gemini-results.json
            }
        } finally {
            Pop-Location
        }
    } else {
        & (Join-Path $root '.venv/Scripts/python.exe') (Join-Path $PSScriptRoot 'hosted_benchmark.py') $candidate --confirmed-free-tier @extra
    }
    $result = $LASTEXITCODE
} finally {
    [Environment]::SetEnvironmentVariable($variable, $previous, 'Process')
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    $secret.Dispose()
}
exit $result
