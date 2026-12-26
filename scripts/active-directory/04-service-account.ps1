# Creates the help desk simulator's service account with the least privilege it needs.
# - Account Operators: can manage employee accounts (lock/disable/reset), cannot touch admins
# - Remote Management Users: allowed to connect over WinRM
# The password is generated on the Proxmox host and stored there (chmod 600); never commit it.
Import-Module ActiveDirectory
$pw = Read-Host "Service account password" -AsSecureString
New-ADUser -Name 'svc-helpdesk' -SamAccountName 'svc-helpdesk' -UserPrincipalName 'svc-helpdesk@lockwave.local' `
  -Path 'OU=Admins,OU=Lockwave,DC=lockwave,DC=local' -AccountPassword $pw -Enabled $true -PasswordNeverExpires $true `
  -Description 'Service account for the Lockwave ticket simulator (least privilege)'
Add-ADGroupMember -Identity 'Account Operators' -Members 'svc-helpdesk'
Add-ADGroupMember -Identity 'Remote Management Users' -Members 'svc-helpdesk'

# On a domain controller, WinRM's root permission list (RootSDDL) does not include
# Remote Management Users (S-1-5-32-580) by default, so the account got "Access is denied".
# Add that group instead of making the service account an administrator:
Set-Item WSMan:/localhost/Service/RootSDDL -Value 'O:NSG:BAD:P(A;;GA;;;BA)(A;;GR;;;IU)(A;;GXGR;;;S-1-5-32-580)S:P(AU;FA;GA;;;WD)(AU;SA;GXGW;;;WD)' -Force
