# Lockwave Security - DC01 setup, part 1
# Installs the Active Directory Domain Services role and renames the server to DC01.
# Run once on a fresh Windows Server 2022 VM that already has a static IP.

Write-Host "Installing Active Directory Domain Services (takes a few minutes)..." -ForegroundColor Cyan
Install-WindowsFeature AD-Domain-Services -IncludeManagementTools | Format-Table Success, RestartNeeded, FeatureResult

Rename-Computer -NewName DC01 -Force
Write-Host "Done. Renamed to DC01 - restarting in 10 seconds." -ForegroundColor Green
Start-Sleep 10
Restart-Computer -Force
