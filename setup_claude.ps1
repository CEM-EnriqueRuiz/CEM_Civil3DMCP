# Installs the Civil 3D MCP on this computer: the Python server's environment, the .NET plugin as an autoload bundle,
# and the server's two entries in the Claude desktop app.
# Run: double-click setup_claude.bat (re-runnable). Another port than the default 8766: setup_claude.ps1 -Port <port>.
param([int]$Port = 8766)
$ErrorActionPreference = "Stop"
$repo = $PSScriptRoot
# Cemengal: the log is %TEMP%\Cemengal\Civil3DMCP\setup-yyyyMMdd.log (the plugin prunes that folder), never next to this
# script (docs/decisions/0003-no-acc-writes-temp-folder.md).
$logs = Join-Path ([IO.Path]::GetTempPath()) "Cemengal\Civil3DMCP"
New-Item -ItemType Directory -Force $logs | Out-Null
$log = Join-Path $logs "setup-$(Get-Date -Format yyyyMMdd).log"
Start-Transcript -Path $log -Append | Out-Null
try {
Write-Host "== Civil 3D MCP setup in $repo"
Write-Host "Log: $log"

# ---- 1. Python MCP server ------------------------------------------------
$core = Join-Path $repo "..\..\CEM_PythonExtended\software_mcp"
if (-not (Test-Path (Join-Path $core "pyproject.toml"))) { throw "CEM_PythonExtended is missing beside CEM_IA: clone or pull it ($core)." }
$server = Join-Path $repo "server"
$python = Join-Path $server ".venv\Scripts\python.exe"
$ErrorActionPreference = "Continue"   # python and pip write warnings to stderr
# -P, here and in every start below: Python never runs the code of the folder it is started in (CWE-427).
if (-not (Test-Path $python)) {
  $base = (Get-Command python -ErrorAction SilentlyContinue).Source
  if (-not $base) { throw "Python not found on PATH. Install Python 3.12 or later from python.org and re-run." }
  & $base -P -c "import sys; sys.exit(sys.version_info < (3, 12))"
  if ($LASTEXITCODE -ne 0) { throw "Python 3.12 or later is needed; $base is older." }
  & $base -P -m venv (Join-Path $server ".venv")
  if ($LASTEXITCODE -ne 0) { throw "The Python environment could not be created" }
}
& $python -P -m pip install --disable-pip-version-check --quiet -e $core -e $server 2>&1 | ForEach-Object { "$_" } | Out-Host
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
& $python -P -c "import cem_civil3d_mcp.service"
if ($LASTEXITCODE -ne 0) { throw "The MCP server does not start" }
$ErrorActionPreference = "Stop"
Write-Host "MCP server installed: $python" -ForegroundColor Green

# ---- 2. Locate Civil 3D and copy reference DLLs -----------------------------
$acadDirs = @()
Get-ChildItem "HKLM:\SOFTWARE\Autodesk\AutoCAD" -ErrorAction SilentlyContinue | ForEach-Object {
  Get-ChildItem $_.PSPath -ErrorAction SilentlyContinue | ForEach-Object {
    $loc = (Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue).AcadLocation
    if ($loc) { $acadDirs += $loc }
  }
}
# fallbacks: the running acad.exe, then common install roots
Get-Process acad -ErrorAction SilentlyContinue | ForEach-Object { if ($_.Path) { $acadDirs += (Split-Path $_.Path) } }
foreach ($root in @("$env:ProgramFiles\Autodesk", "D:\Archivos de programa\Autodesk", "C:\Archivos de programa\Autodesk")) {
  if (Test-Path $root) {
    Get-ChildItem $root -Directory -ErrorAction SilentlyContinue | ForEach-Object {
      $acadDirs += $_.FullName
      Get-ChildItem $_.FullName -Directory -ErrorAction SilentlyContinue | ForEach-Object { $acadDirs += $_.FullName }
    }
  }
}
$civilDir = $acadDirs | Select-Object -Unique | Where-Object { (Test-Path (Join-Path $_ "acad.exe")) -and ((Test-Path (Join-Path $_ "AeccDbMgd.dll")) -or (Test-Path (Join-Path $_ "C3D\AeccDbMgd.dll"))) } |
  Sort-Object { (Get-Item (Join-Path $_ "acad.exe")).VersionInfo.FileVersionRaw } -Descending |
  Select-Object -First 1
if (-not $civilDir) { throw "Could not find a Civil 3D install (AeccDbMgd.dll) via the registry." }
Write-Host "Civil 3D found in: $civilDir"
$refs = Join-Path $repo "C_References"
foreach ($dll in "accoremgd.dll","AcDbMgd.dll","acmgd.dll","AcWindows.dll","AdWindows.dll","AecBaseMgd.dll","AeccDbMgd.dll") {
  $src = @($civilDir, (Join-Path $civilDir "C3D"), (Join-Path $civilDir "ACA")) | ForEach-Object { Join-Path $_ $dll } | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $src) { $src = Get-ChildItem $civilDir -Recurse -Filter $dll -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName }
  Write-Host "  $dll <- $src"
  if (-not $src) { throw "Missing $dll in $civilDir" }
  Copy-Item $src $refs -Force
}
Write-Host "Reference DLLs copied" -ForegroundColor Green

# ---- 3. Build the plugin -----------------------------------------------------
# Civil 3D 2027 (R26) is built on .NET 10 -> the plugin needs the .NET 10 SDK
$dotnet = (Get-Command dotnet -ErrorAction SilentlyContinue).Source
$ErrorActionPreference = "Continue"   # .NET writes banners/warnings to stderr
$hasSdk10 = $dotnet -and ((& $dotnet --list-sdks 2>$null) -match '^10\.')
if (-not $hasSdk10) {
  Write-Host "Installing .NET 10 SDK with winget (accept the UAC prompt)..." -ForegroundColor Yellow
  winget install --id Microsoft.DotNet.SDK.10 --exact --silent --accept-package-agreements --accept-source-agreements | Out-Host
  $dotnet = "$env:ProgramFiles\dotnet\dotnet.exe"
  if (-not ((& $dotnet --list-sdks 2>$null) -match '^10\.')) { throw ".NET 10 SDK install did not complete" }
}
& $dotnet --list-sdks 2>$null | Out-Host
$proj = Join-Path $repo "plugin\Civil3dMcpPlugin\Civil3dMcpPlugin.csproj"
$out  = Join-Path $repo "plugin\Civil3dMcpPlugin\bin\Release\publish"
$env:DOTNET_NOLOGO = "1"
& $dotnet publish $proj -c Release -o $out 2>&1 | ForEach-Object { "$_" } | Out-Host
if ($LASTEXITCODE -ne 0) { throw "dotnet publish failed" }
$ErrorActionPreference = "Stop"
Write-Host "Plugin built: $out" -ForegroundColor Green

# ---- 4. Port ----------------------------------------------------------------------
# Cemengal: 8766 is the default of the plugin, the server and this script; 8080 is the Revit MCP's
# (docs/decisions/0002-own-port-8766.md). CIVIL3D_PORT is persisted only for another port, passed with -Port.
$DefaultPort = 8766
$owner = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($owner) {
  $proc = (Get-Process -Id $owner.OwningProcess -ErrorAction SilentlyContinue).ProcessName
  if ($proc -ne "acad") { throw "Port $Port is used by '$proc'. Re-run with a free port: setup_claude.ps1 -Port <port>" }
}
if ($Port -ne $DefaultPort) { [Environment]::SetEnvironmentVariable("CIVIL3D_PORT", "$Port", "User"); Write-Host "CIVIL3D_PORT = $Port (user environment variable)" }
else {
  $persisted = [Environment]::GetEnvironmentVariable("CIVIL3D_PORT", "User")
  if ($persisted) {
    # A value left by an earlier run would make the plugin listen there while Claude calls the default.
    [Environment]::SetEnvironmentVariable("CIVIL3D_PORT", $null, "User")
    Write-Host "Removed the persisted CIVIL3D_PORT=${persisted}: the default $DefaultPort applies" -ForegroundColor Yellow
  }
  Write-Host "Port $Port (the default; nothing persisted)"
}

# ---- 5. Autoload bundle --------------------------------------------------------
$bundle = Join-Path $env:APPDATA "Autodesk\ApplicationPlugins\CEM_Civil3DMCP.bundle"
$contents = Join-Path $bundle "Contents"
if (Test-Path $contents) {
  try { Remove-Item $contents -Recurse -Force } catch { Write-Host "Bundle files in use (Civil 3D open?) - copying over them" -ForegroundColor Yellow }
}
New-Item -ItemType Directory -Force $contents | Out-Null
Copy-Item (Join-Path $out "*") $contents -Recurse -Force -ErrorAction Continue
# Cemengal: the plugin needs the shared C# libraries beside it (CemTempFolder, docs/decisions/0003; the service link).
foreach ($dll in "Civil3dMcpPlugin.dll", "CEM_CSharpExtended.dll", "CEM_CSharpExtended.Connection.Service.dll") {
  if (-not (Test-Path (Join-Path $contents $dll))) { throw "The bundle lacks $dll - is Civil 3D holding the old files? Close it and re-run." }
}
@"
<?xml version="1.0" encoding="utf-8"?>
<ApplicationPackage SchemaVersion="1.0" AppVersion="1.0.0" Name="CEM Civil3D MCP"
  Description="Executes C# from the Civil 3D MCP server" Author="Cemengal"
  ProductCode="{7C1E3A52-3B7E-4D0E-9C55-2D4E5C3D0A11}" UpgradeCode="{0B9A6F0C-8E4A-4F43-9E2B-6A1D5C3D0A12}">
  <CompanyDetails Name="Cemengal" />
  <Components>
    <RuntimeRequirements OS="Win64" Platform="Civil3D" SeriesMin="R26.0" />
    <ComponentEntry AppName="CEM_Civil3DMCP" ModuleName="./Contents/Civil3dMcpPlugin.dll"
      LoadOnAutoCADStartup="True" AppDescription="Civil 3D MCP listener">
    </ComponentEntry>
  </Components>
</ApplicationPackage>
"@ | Set-Content -Encoding UTF8 (Join-Path $bundle "PackageContents.xml")
Write-Host "Autoload bundle installed: $bundle" -ForegroundColor Green

# ---- 6. Register with Claude ------------------------------------------------------
# The file holds other servers' tokens, and PowerShell's error for a JSON it cannot read repeats the text: the transcript keeps
# it even when this script catches it. So it is read in a runspace of its own, which no transcript sees, and gives nothing.
function Read-ClaudeConfig([string]$Path) {
  $reader = [powershell]::Create()
  try { $reader.AddScript('param($p) try { Get-Content -LiteralPath $p -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop } catch { }').AddArgument($Path).Invoke() }
  finally { $reader.Dispose() }
}
$configs = @("$env:APPDATA\Claude\claude_desktop_config.json")
Get-ChildItem "$env:LOCALAPPDATA\Packages" -Directory -Filter "Claude*" -ErrorAction SilentlyContinue | ForEach-Object {
  $configs += Join-Path $_.FullName "LocalCache\Roaming\Claude\claude_desktop_config.json"
}
$existing = @($configs | Where-Object { Test-Path $_ })
if ($existing.Count -eq 0) { throw "No claude_desktop_config.json found" }
foreach ($cfg in $existing) {
  $json = Read-ClaudeConfig $cfg
  if ($json -isnot [Management.Automation.PSCustomObject]) {
    throw "$cfg could not be read as valid JSON, so it was left as it is. Fix it, or close the program that has it open, and re-run."
  }
  Copy-Item $cfg "$cfg.bak-cem-civil3dmcp" -Force
  if (-not $json.mcpServers) { $json | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{}) }
  # The Node server this one replaced, under its two names; an entry a person wrote for something else stays.
  foreach ($old in "civil3d", "cem-civil3dmcp-local") {
    if ("$($json.mcpServers.$old.command)" -match '(^|[\\/])node(\.exe)?$') { $json.mcpServers.PSObject.Properties.Remove($old) }
  }
  # This computer, read-only, without an account; and the service, by the person's CEM role.
  $default = [pscustomobject]@{ command = $python; args = @("-P", "-m", "cem_civil3d_mcp") }
  if ($Port -ne $DefaultPort) { $default | Add-Member -NotePropertyName env -NotePropertyValue ([pscustomobject]@{ CIVIL3D_PORT = "$Port" }) }
  $service = [pscustomobject]@{ command = $python; args = @("-P", "-m", "cem_civil3d_mcp", "--transport", "bridge") }
  $json.mcpServers | Add-Member -NotePropertyName "cem-civil3dmcp-default" -NotePropertyValue $default -Force
  $json.mcpServers | Add-Member -NotePropertyName "cem-civil3dmcp" -NotePropertyValue $service -Force
  # Beside it, and then in its place in one step: if anything fails, the person's file is as it was and no copy stays.
  $new = "$cfg.new-cem-civil3dmcp"
  try {
    [IO.File]::WriteAllText($new, ($json | ConvertTo-Json -Depth 20), (New-Object Text.UTF8Encoding($false)))
    [IO.File]::Replace($new, $cfg, [NullString]::Value)
  }
  finally { [IO.File]::Delete($new) }
  Write-Host "Registered cem-civil3dmcp-default and cem-civil3dmcp in $cfg"
  Write-Host ("Servers now in config: " + (($json.mcpServers.PSObject.Properties | ForEach-Object Name) -join ", "))
}

Write-Host ""
Write-Host "Done. Restart Civil 3D (or NETLOAD $contents\Civil3dMcpPlugin.dll) and restart Claude." -ForegroundColor Green
Write-Host "To use it with your CEM role, in Civil 3D press CEM_Civil3DMCP (Cemengal tab, panel CEM_AI) and sign in (cem-civil3dmcp)."
}
catch { Write-Host "SETUP FAILED: $_" -ForegroundColor Red; $setupFailed = $true }
finally { Stop-Transcript | Out-Null }
if ($setupFailed) { exit 1 }
