$ErrorActionPreference = "Continue"
Write-Host "RoadSense AI environment check"
py -3.11 --version
if ($LASTEXITCODE -ne 0) { Write-Warning "Python 3.11 is required." }
node --version
if ($LASTEXITCODE -ne 0) { Write-Warning "Node.js 20+ is required for the frontend." }
npm --version
Write-Host "Available memory:"
Get-CimInstance Win32_OperatingSystem | Select-Object @{Name="FreeRAM_GB";Expression={[math]::Round($_.FreePhysicalMemory/1MB,2)}}
