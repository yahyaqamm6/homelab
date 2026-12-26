# Lockwave Security - DC01 setup, part 2
# Promotes DC01 to the first domain controller of a new forest: lockwave.local
# The DSRM password is typed at the prompt, never stored in this file.

Write-Host "Creating the lockwave.local domain. DC01 restarts by itself when done." -ForegroundColor Cyan
$dsrm = Read-Host "Type a Directory Services Restore Mode (DSRM) password" -AsSecureString
Install-ADDSForest -DomainName "lockwave.local" -DomainNetbiosName "LOCKWAVE" -InstallDns -SafeModeAdministratorPassword $dsrm -Force
