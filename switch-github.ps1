<#
.SYNOPSIS
    Switch GitHub accounts and login via Brave browser.
.DESCRIPTION
    Easily switch between Account 1 (Shirochan1 / rendyshirodev@gmail.com)
    and Account 2 (galih12bayu / roverrrrr123@gmail.com).
#>

[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [string]$Target = "status",

    [Parameter(Position=1)]
    [string]$Extra = ""
)

$BravePath = "C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
$GhPath = "C:\Program Files\GitHub CLI\gh.exe"

$Accounts = @{
    "1" = @{
        "Id"    = "1"
        "Name"  = "Shirochan1"
        "Email" = "rendyshirodev@gmail.com"
        "Alias" = "shiro"
    }
    "2" = @{
        "Id"    = "2"
        "Name"  = "galih12bayu"
        "Email" = "roverrrrr123@gmail.com"
        "Alias" = "rover"
    }
}

# Resolve input alias
$SelectedId = $null
if ($Target -in @("1", "shiro", "rendy")) { $SelectedId = "1" }
elseif ($Target -in @("2", "rover", "galih")) { $SelectedId = "2" }
elseif ($Target -eq "login") {
    if ($Extra -in @("2", "rover", "galih")) { $SelectedId = "2" }
    else { $SelectedId = "1" }
}

function Show-Status {
    $curName = (git config --get user.name)
    $curEmail = (git config --get user.email)
    $curCredUser = (git config --get credential.https://github.com.username)

    Write-Host "`n========================================================" -ForegroundColor Cyan
    Write-Host "             GITHUB ACCOUNT MANAGER (ROVER)" -ForegroundColor Cyan
    Write-Host "========================================================" -ForegroundColor Cyan
    Write-Host " Akun Aktif Saat Ini:" -ForegroundColor Yellow
    Write-Host "   Git user.name  : $curName"
    Write-Host "   Git user.email : $curEmail"
    if ($curCredUser) {
        Write-Host "   Cred Username  : $curCredUser"
    }
    Write-Host "`n Browser Default Auth:" -ForegroundColor Yellow
    Write-Host "   Brave Browser  : $BravePath"
    
    Write-Host "`n Daftar Akun Tersedia:" -ForegroundColor Yellow
    Write-Host "   [1] Shirochan1   (rendyshirodev@gmail.com)"
    Write-Host "   [2] galih12bayu  (roverrrrr123@gmail.com)"

    Write-Host "`n Cara Penggunaan:" -ForegroundColor Yellow
    Write-Host "   switch-github 1        -> Pindah ke Akun 1 (Shirochan1)"
    Write-Host "   switch-github 2        -> Pindah ke Akun 2 (galih12bayu)"
    Write-Host "   switch-github login 1  -> Login Akun 1 via Brave Browser"
    Write-Host "   switch-github login 2  -> Login Akun 2 via Brave Browser"
    Write-Host "========================================================`n" -ForegroundColor Cyan

    if (Test-Path $GhPath) {
        Write-Host "Status GitHub CLI (gh):" -ForegroundColor DarkGray
        $oldErrorAction = $ErrorActionPreference
        $ErrorActionPreference = 'SilentlyContinue'
        try {
            $status = cmd.exe /c "`"$GhPath`" auth status 2>&1"
            if ($status) {
                $status | Out-String | Write-Host -ForegroundColor DarkGray
            }
        } catch {}
        finally {
            $ErrorActionPreference = $oldErrorAction
        }
    }
}

function Set-Account([string]$Id) {
    $acc = $Accounts[$Id]
    if (-not $acc) {
        Write-Host "Akun tidak dikenali. Pilih 1 atau 2." -ForegroundColor Red
        return
    }

    # 1. Update Global Git Config
    git config --global user.name $acc.Name
    git config --global user.email $acc.Email
    git config --global credential.https://github.com.username $acc.Name
    git config --global credential.helper manager
    git config --global credential.https://github.com.useHttpPath true

    # 2. If in a git repository, also update local config
    $isGit = git rev-parse --is-inside-work-tree 2>$null
    if ($isGit -eq "true") {
        git config user.name $acc.Name
        git config user.email $acc.Email
        git config credential.https://github.com.username $acc.Name
    }

    # 3. If GitHub CLI is installed, switch active user if logged in
    if (Test-Path $GhPath) {
        & $GhPath config set browser "$BravePath" 2>$null
        & $GhPath auth switch --user $acc.Name 2>$null
    }

    Write-Host "`n Berhasil beralih ke Akun $Id :" -ForegroundColor Green
    Write-Host "   Username : $($acc.Name)" -ForegroundColor Cyan
    Write-Host "   Email    : $($acc.Email)" -ForegroundColor Cyan
    Write-Host "   Browser  : Brave Browser ($BravePath)`n" -ForegroundColor DarkGray
}

function Start-BrowserLogin([string]$Id) {
    $acc = $Accounts[$Id]
    Write-Host "`n Membuka Brave Browser untuk login ke GitHub ($($acc.Name) / $($acc.Email))..." -ForegroundColor Cyan

    # Ensure gh browser is configured to Brave
    if (Test-Path $GhPath) {
        & $GhPath config set browser "$BravePath" 2>$null
    }

    # Set account as active in git
    Set-Account $Id

    # Launch GitHub CLI web login or Brave directly
    if (Test-Path $GhPath) {
        Write-Host " Menjalankan GitHub CLI web auth via Brave..." -ForegroundColor Yellow
        Write-Host " Kode login akan disalin otomatis atau muncul di layar." -ForegroundColor Yellow
        & $GhPath auth login --hostname github.com --git-protocol https --web
    } else {
        Start-Process $BravePath "https://github.com/login"
    }
}

# Router
if ($Target -eq "login") {
    Start-BrowserLogin $SelectedId
}
elseif ($SelectedId) {
    if ($Extra -eq "login") {
        Start-BrowserLogin $SelectedId
    } else {
        Set-Account $SelectedId
    }
}
else {
    Show-Status
}
