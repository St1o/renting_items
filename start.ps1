$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Install Docker Desktop and start it, then run this script again."
}
if (-not (Test-Path ".env")) {
    function New-PolkaSecret([int]$Length) {
        $Buffer = New-Object byte[] $Length
        $Generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $Generator.GetBytes($Buffer) } finally { $Generator.Dispose() }
        return ([System.BitConverter]::ToString($Buffer)).Replace("-", "").ToLower()
    }
    $DatabasePassword = New-PolkaSecret 24
    $ApplicationSecret = New-PolkaSecret 40
    $DemoPassword = New-PolkaSecret 8
    $Configuration = "POSTGRES_PASSWORD=$DatabasePassword`nDJANGO_SECRET_KEY=$ApplicationSecret`nPOLKA_DEMO_PASSWORD=$DemoPassword`n"
    [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot ".env"), $Configuration)
    Write-Host "Demo logins: admin, owner, renter, renter2"
    Write-Host "Demo password: $DemoPassword"
} else {
    Write-Host "Using existing .env. POLKA_DEMO_PASSWORD is the demo password."
}
docker compose up --build
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed. Read the output above." }
