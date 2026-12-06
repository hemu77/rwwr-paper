$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows') { throw 'Guest only' }
Write-Output ("Guest interactive={0}; session={1}" -f [Environment]::UserInteractive, (Get-Process -Id $PID).SessionId)
foreach ($n in 'AudioEndpointBuilder','Audiosrv') {
  Set-Service -Name $n -StartupType Manual
  Start-Service -Name $n
}
$zip = Join-Path $env:RUNNER_TEMP 'virtual-audio-25.7.14.zip'
$dir = Join-Path $env:RUNNER_TEMP 'virtual-audio-25.7.14'
curl.exe -fsSL --max-time 30 'https://github.com/VirtualDrivers/Virtual-Audio-Driver/releases/download/25.7.14/Virtual.Audio.Driver.Signed.-.25.7.14.zip' -o $zip
if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $zip).Hash -ne 'dd10560994de65a7e587fb8b93c0d7e9838292d9c3566a0976c2786d727292bd') {throw 'Driver release hash mismatch'}
Expand-Archive -LiteralPath $zip -DestinationPath $dir
$inf = @(Get-ChildItem -LiteralPath $dir -Recurse -File -Filter '*.inf' | Where-Object { (Get-Content -LiteralPath $_.FullName -Raw) -match 'ROOT\\VirtualAudioDriver' })
if ($inf.Count -ne 1) {throw 'No unique expected root INF'}
$cat = @(Get-ChildItem -LiteralPath $inf[0].DirectoryName -File -Filter '*.cat')
if ($cat.Count -ne 1) {throw 'No unique driver catalogue'}
$signature = Get-AuthenticodeSignature -LiteralPath $cat[0].FullName
Write-Output ("Catalog: {0}; signer={1}" -f $signature.Status,$signature.SignerCertificate.Subject)
if ($signature.Status -ne 'Valid') {throw 'Invalid driver catalogue; no install'}
$kits = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10'
$sigtool = Get-ChildItem -LiteralPath $kits -Filter signtool.exe -File -Recurse -ErrorAction SilentlyContinue | Where-Object {$_.Directory.Name -eq 'x64'} | Sort-Object FullName -Descending | Select-Object -First 1
if (!$sigtool) {throw 'No kernel signing verifier; no install'}
& $sigtool.FullName verify /kp $cat[0].FullName
if ($LASTEXITCODE -ne 0) {throw 'Windows kernel signature policy rejected this catalogue; no test signing, trust changes, or reboot'}
pnputil /add-driver $inf[0].FullName
if ($LASTEXITCODE -ne 0) {throw 'PnP rejected driver'}
# Create exactly this guest-only root device. Use SetupAPI if the WDK is absent.
$devcon = Get-ChildItem -LiteralPath $kits -Filter devcon.exe -File -Recurse -ErrorAction SilentlyContinue | Where-Object {$_.Directory.Name -eq 'x64'} | Select-Object -First 1
if (!$devcon) {
  python tools/guest_audio_root.py
} else {
  if ((Get-AuthenticodeSignature -LiteralPath $devcon.FullName).Status -ne 'Valid') {throw 'No verified WDK tool'}
  & $devcon.FullName install $inf[0].FullName 'ROOT\VirtualAudioDriver'
}
if ($LASTEXITCODE -ne 0) {throw "Root install did not finish without reboot: $LASTEXITCODE"}
Get-PnpDevice -PresentOnly -Class AudioEndpoint | Select-Object Status,FriendlyName
