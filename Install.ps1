param([switch]$Remove,[switch]$SessionOnly)
$ErrorActionPreference = 'Stop'
$studio = $PSScriptRoot
$existing = Get-Command vikash -ErrorAction SilentlyContinue
if (!$Remove -and $existing -and $existing.Source -ne (Join-Path $studio 'vikash.cmd')) { throw 'vikash is already registered elsewhere. No changes made.' }
if (!$SessionOnly) {
    $old = [Environment]::GetEnvironmentVariable('Path','User')
    $parts = @($old -split ';')
    if ($Remove -and $studio -in $parts) {
        [Environment]::SetEnvironmentVariable('Path',(($parts | Where-Object { $_ -ne $studio }) -join ';'),'User')
    } elseif (!$Remove -and $studio -notin $parts) {
        [Environment]::SetEnvironmentVariable('Path',($old.TrimEnd(';')+';'+$studio),'User')
    }
}
if ($Remove) {
    $env:Path = (($env:Path -split ';' | Where-Object { $_ -ne $studio }) -join ';')
} else {
    if ($studio -notin ($env:Path -split ';')) { $env:Path += ';'+$studio }
    & (Join-Path $studio 'vikash.cmd') help
    if ($LASTEXITCODE) { throw 'CLI validation failed' }
}
