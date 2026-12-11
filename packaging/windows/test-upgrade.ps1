param([Parameter(Mandatory=$true)][string]$Installer,
      [Parameter(Mandatory=$true)][string]$ExpectedVersion,
      [Parameter(Mandatory=$true)][ValidateSet('3.4.2','3.5.0')][string]$PreviousVersion,
      [Parameter(Mandatory=$true)][string]$InstallDir,
      [Parameter(Mandatory=$true)][string]$ReportDir)
$ErrorActionPreference = 'Stop'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{5747A1D2-BB21-43D9-A66D-B773F41F4E2A}_is1'
$hashes = @{
  '3.4.2' = '7e4ef489bba7a31500fe51dbcd69d53e32ccc7d89b2289a97fe8662929899398'
  '3.5.0' = '850984c0f1bb9a0e931f33527e42215911a79ec74de4a03107bda511015d4950'
}
$oldName = "WalkSim-Mobility-$PreviousVersion-Windows-x64-Setup.exe"
$old = Join-Path $env:RUNNER_TEMP $oldName
Invoke-WebRequest -Uri "https://github.com/VanLinux/walksim-mobility/releases/download/windows-v$PreviousVersion/$oldName" -OutFile $old
if ((Get-FileHash $old).Hash.ToLower() -ne $hashes[$PreviousVersion]) { throw 'Hash histórico incorrecto' }
$commonArgs = @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
function Invoke-Setup([string]$Path, [string]$Label, [string[]]$Extra = @()) {
    $log = Join-Path $ReportDir "$Label.log"
    $p = Start-Process $Path -ArgumentList ($commonArgs + $Extra + "/LOG=`"$log`"") -PassThru
    if (-not $p.WaitForExit(300000)) { throw "Tiempo agotado: $Label" }
    return $p.ExitCode
}
if ((Invoke-Setup $old 'historico' @("/DIR=`"$InstallDir`"")) -ne 0) { throw 'Falló instalar versión histórica' }
$exe = Join-Path $InstallDir 'WalkSim.exe'
$originalHash = (Get-FileHash $exe).Hash
if ((Get-Item $exe).VersionInfo.ProductVersion -ne $PreviousVersion) { throw 'Versión histórica incorrecta' }
if ((Get-ItemProperty $key).DisplayVersion -ne $PreviousVersion) { throw 'Identidad histórica incorrecta' }
if ((Get-ItemProperty $key).InstallLocation.TrimEnd('\') -ne $InstallDir) { throw 'Ruta histórica incorrecta' }
$oldResults = Join-Path $ReportDir 'historical'
New-Item -ItemType Directory -Force -Path $oldResults | Out-Null
$oldCheck = Join-Path $oldResults 'check.json'
$oldProcess = Start-Process $exe -ArgumentList @('--self-test',"`"$oldCheck`"") -PassThru
if (-not $oldProcess.WaitForExit(300000) -or $oldProcess.ExitCode -ne 0) { throw 'Microsimulación histórica fallida' }
$oldCheckData = Get-Content $oldCheck -Raw | ConvertFrom-Json
if (-not $oldCheckData.ok -or $oldCheckData.version -ne $PreviousVersion) { throw 'Diagnóstico histórico incorrecto' }
$oldProject = Join-Path $oldResults 'Práctica México.wksim'
Copy-Item $oldProject (Join-Path $ReportDir 'legacy.wksim')
$personal = Join-Path $InstallDir 'Trabajos del estudiante'
New-Item -ItemType Directory -Path $personal | Out-Null
Copy-Item $oldProject (Join-Path $personal 'Práctica México.wksim')
Copy-Item (Join-Path $oldResults 'Cruce México.csv') $personal
Copy-Item (Join-Path $oldResults 'walkway.tex') $personal
Copy-Item (Join-Path $oldResults 'walkway_figuras') $personal -Recurse
Copy-Item (Join-Path $oldResults 'WalkSim-instalado.png') $personal
# Un ejemplo distribuido que fue editado localmente también debe sobrevivir.
$editedExample = Get-ChildItem (Join-Path $InstallDir 'examples') -Filter '*.wksim' | Select-Object -First 1
Add-Content -LiteralPath $editedExample.FullName -Value ' '
$exampleHash = (Get-FileHash $editedExample.FullName).Hash
$files = @(Get-ChildItem $personal -File -Recurse | Get-FileHash)
$settings = 'HKCU:\Software\VanLinux\WalkSim Mobility\appearance'
New-Item -Path $settings -Force | Out-Null
New-ItemProperty -Path $settings -Name 'theme' -Value 'dark' -PropertyType String -Force | Out-Null
'dark' | Set-Content (Join-Path $ReportDir 'expected-theme.txt')
# Caminar por la vía de cierre normal: no matar la aplicación ni forzar cierre.
$app = Start-Process $exe -PassThru
try {
    $deadline = (Get-Date).AddSeconds(30)
    do {
        Start-Sleep -Milliseconds 200
        $app.Refresh()
        if ($app.HasExited) { throw 'La aplicación histórica no inició' }
    } until ($app.MainWindowHandle -ne 0 -or (Get-Date) -gt $deadline)
    if ($app.MainWindowHandle -eq 0) { throw 'No abrió la ventana histórica' }
    if ((Invoke-Setup $Installer 'bloqueo-app') -eq 0) { throw 'Se actualizó con WalkSim abierto' }
    $app.Refresh()
    if ($app.HasExited) { throw 'El instalador cerró WalkSim sin permiso' }
    if ((Get-FileHash $exe).Hash -ne $originalHash) { throw 'Se modificó el ejecutable abierto' }
    if (-not $app.CloseMainWindow()) { throw 'No se pudo cerrar normalmente' }
    if (-not $app.WaitForExit(15000)) { throw 'No cerró normalmente' }
} finally {
    if (-not $app.HasExited) { $app.Kill() }
}
$lock = [IO.File]::Open($exe, 'Open', 'Read', 'None')
try {
    if ((Invoke-Setup $Installer 'archivo-bloqueado') -eq 0) { throw 'No detectó archivo bloqueado' }
} finally { $lock.Dispose() }
if ((Get-FileHash $exe).Hash -ne $originalHash) { throw 'El bloqueo dañó el ejecutable' }
# Interrupción real de la copia: la versión anterior queda ejecutable y el instalador se repite.
if ($PreviousVersion -eq '3.5.0') {
    $runtime = Join-Path $InstallDir "_runtime_$ExpectedVersion"
    $p = Start-Process $Installer -ArgumentList ($commonArgs + "/LOG=`"$ReportDir\interrumpido.log`"") -PassThru
    $deadline = (Get-Date).AddSeconds(90)
    do {
        Start-Sleep -Milliseconds 100
        $p.Refresh()
        if ($p.HasExited) { throw 'No se alcanzó el punto de interrupción' }
    } until ((Test-Path $runtime) -or (Get-Date) -gt $deadline)
    if (-not (Test-Path $runtime)) { throw 'No se inició staging' }
    & "$env:SystemRoot\System32\taskkill.exe" /PID $p.Id /T /F | Out-Null
    $null = $p.WaitForExit(15000)
    Start-Sleep -Seconds 2
    if ((Get-FileHash $exe).Hash -ne $originalHash) { throw 'La interrupción dañó el ejecutable anterior' }
    $recoveryDir = Join-Path $ReportDir 'recovery'
    New-Item -ItemType Directory -Force -Path $recoveryDir | Out-Null
    $recoveryCheck = Join-Path $recoveryDir 'after-interrupt.json'
    $p = Start-Process $exe -ArgumentList @('--self-test',"`"$recoveryCheck`"") -PassThru
    if (-not $p.WaitForExit(300000) -or $p.ExitCode -ne 0) { throw 'La versión anterior no sobrevivió' }
}
# El autodiagnóstico 3.5.0 cambia el tema a claro al comprobar ambos temas.
# Restablecer la preferencia antes de medir sólo el efecto del instalador.
Set-ItemProperty $settings -Name theme -Value 'dark'
if ((Get-ItemProperty $settings).theme -ne 'dark') { throw 'No se preparó la preferencia de prueba' }
# Actualización sin /DIR, ni desinstalador: la identidad previa decide la ruta.
$other = Start-Process "$env:SystemRoot\System32\ping.exe" -ArgumentList @('-t','127.0.0.1') -PassThru -WindowStyle Hidden
try {
    if ((Invoke-Setup $Installer 'actualizacion') -ne 0) { throw 'Falló actualización directa' }
    if ($other.HasExited) { throw 'Se cerró proceso de otra aplicación' }
} finally { if (-not $other.HasExited) { $other.Kill() } }
function Assert-Upgrade {
    if ((Get-Item $exe).VersionInfo.ProductVersion -ne $ExpectedVersion) { throw 'Versión incorrecta' }
    $entry = Get-ItemProperty $key
    if ($entry.DisplayVersion -ne $ExpectedVersion -or $entry.InstallLocation.TrimEnd('\') -ne $InstallDir) {
        throw 'Se alteró identidad o ruta'
    }
    $entries = @(Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall' | Get-ItemProperty |
        Where-Object { $_.DisplayName -like 'WalkSim Mobility*' })
    if ($entries.Count -ne 1) { throw 'Instalación duplicada' }
    foreach ($f in $files) { if ((Get-FileHash $f.Path).Hash -ne $f.Hash) { throw "Archivo personal cambiado: $($f.Path)" } }
    if ((Get-FileHash $editedExample.FullName).Hash -ne $exampleHash) { throw 'Ejemplo del usuario fue sobrescrito' }
    if ((Get-ItemProperty $settings).theme -ne 'dark') { throw 'Tema perdido' }
}
Assert-Upgrade
# Desactivar downgrade con registro que anuncia versión futura; prueba la guarda del instalador nuevo.
Set-ItemProperty $key -Name DisplayVersion -Value '99.0.0'
try {
    if ((Invoke-Setup $Installer 'downgrade') -eq 0) { throw 'Se permitió downgrade' }
} finally { Set-ItemProperty $key -Name DisplayVersion -Value $ExpectedVersion }
Assert-Upgrade
if ((Invoke-Setup $Installer 'reinstalacion') -ne 0) { throw 'Falló reinstalación' }
Assert-Upgrade
Write-Output "Actualización $PreviousVersion -> $ExpectedVersion verificada."
