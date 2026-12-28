$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$root = $PSScriptRoot
$m = Get-Content -Raw -LiteralPath (Join-Path $root "mod.json") | ConvertFrom-Json
if ($m.version -notmatch '^\d+\.\d+\.\d+$') { throw "Invalid version" }
$files = @("mod.json","README.md","code/main.js","code/python/hooks.py","code/python/rerolls.py","code/python/reservation.py","code/python/bargains.py","code/python/special_stock.py","code/python/pawn.py")
$dist=Join-Path $root "dist"
New-Item -ItemType Directory -Path $dist -Force | Out-Null
$output=Join-Path $dist ("ShopUpgrades-"+$m.version+".zip")
$tmp=$output+"."+[Guid]::NewGuid().ToString("N")+".tmp"
$zip=[IO.Compression.ZipFile]::Open($tmp,[IO.Compression.ZipArchiveMode]::Create)
try {
 foreach($file in $files) {
  if (!(Test-Path -LiteralPath (Join-Path $root $file) -PathType Leaf)) { throw "Missing $file" }
  [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,(Join-Path $root $file),$file,[IO.Compression.CompressionLevel]::Optimal) | Out-Null
 }
} finally { $zip.Dispose() }
Move-Item -LiteralPath $tmp -Destination $output -Force
Write-Host "Created $output"
