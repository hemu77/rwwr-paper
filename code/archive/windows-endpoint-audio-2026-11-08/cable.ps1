$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows') { throw 'Disposable Windows guest only' }
foreach ($n in 'AudioEndpointBuilder','Audiosrv') { Set-Service $n -StartupType Manual; Start-Service $n }
# Query the running kernel, not the VM's boot store (which a hosted guest may not expose).
python -c "import ctypes as c; v=(c.c_uint32*2)(8,0); r=c.windll.ntdll.NtQuerySystemInformation(103,c.byref(v),8,None); print('Kernel code integrity:',r,hex(v[1]),flush=True); assert r==0 and v[1]&1 and not v[1]&0xa2, 'Kernel integrity enforcement disabled, debug or test mode'"
if ($LASTEXITCODE -ne 0) { throw 'Normal live kernel signing enforcement required' }
$dest = Join-Path $env:RUNNER_TEMP 'vac-trial'
$zip = Join-Path $env:RUNNER_TEMP 'vac471.zip'
curl.exe -fsSL --retry 1 --max-time 45 https://software.muzychenko.net/trials/vac471.zip -o $zip
if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $zip).Hash -ne '380338e5cf4e9186c7e5fc44db1509761369e61eafbb650b139a58f7c3ecf2a6') {throw 'Trial package mismatch'}
Expand-Archive -LiteralPath $zip -DestinationPath $dest
$cat = Join-Path $dest vrtaucbl.cat
$inf = Join-Path $dest vrtaucbl.inf
$sig = Get-AuthenticodeSignature -LiteralPath $cat
Write-Output ("VAC catalog: {0}; signer: {1}" -f $sig.Status,$sig.SignerCertificate.Subject)
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Microsoft|Muzychenko') {throw 'Untrusted VAC catalog'}
if (-not (Select-String -LiteralPath $inf -Pattern '^HardwareId\s*=\s*"VirtualAudioCable_83ed7f0e"' -Quiet)) {throw 'Unexpected INF'}
pnputil /add-driver $inf
if ($LASTEXITCODE -ne 0) {throw "Windows refused original signed trial package: $LASTEXITCODE"}
python tools/guest_vac_root.py
if ($LASTEXITCODE -ne 0) {throw 'Device registration failed'}
pnputil /add-driver $inf /install
if ($LASTEXITCODE -ne 0) {throw "Windows refused to bind the original driver: $LASTEXITCODE"}
foreach ($i in 1..15) {
  $ends=@(Get-PnpDevice -PresentOnly -Class AudioEndpoint -ErrorAction SilentlyContinue | Where-Object {$_.Status -eq 'OK' -and $_.FriendlyName -like '*Virtual Audio Cable*'})
  if ($ends.Count -ge 2) { $ends | Format-List Status,FriendlyName,InstanceId; exit 0 }
  Start-Sleep -Seconds 1
}
Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -like '*Virtual Audio*' } | Format-List Status,FriendlyName,InstanceId,Problem
throw 'No healthy VAC recording/render pair; stopping before loading speech or Qwen'
