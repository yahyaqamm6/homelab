# Lockwave Security - part 3: build the company in Active Directory
# Creates OUs per department, security groups, 10 employees, a separate admin account,
# and an account lockout policy so lockout tickets behave like a real company.
Import-Module ActiveDirectory
$domain = "DC=lockwave,DC=local"
$pw = Read-Host "Type a starting password for all employees" -AsSecureString

# OUs (folders)
New-ADOrganizationalUnit -Name "Lockwave" -Path $domain
$root = "OU=Lockwave,$domain"
foreach ($ou in "Employees","Groups","Computers","Admins") { New-ADOrganizationalUnit -Name $ou -Path $root }
$emp = "OU=Employees,$root"
$depts = "IT","Sales","Marketing","HR","Finance"
foreach ($d in $depts) {
  New-ADOrganizationalUnit -Name $d -Path $emp
  New-ADGroup -Name "$d-Team" -GroupScope Global -GroupCategory Security -Path "OU=Groups,$root" -Description "$d department"
}
New-ADGroup -Name "Helpdesk-Operators" -GroupScope Global -GroupCategory Security -Path "OU=Groups,$root" -Description "Can reset passwords and unlock accounts"

# Employees (fictional)
$people = @(
  @("Yahya","Qamar","IT","IT Support Specialist"),
  @("Omar","Farooq","IT","Help Desk Technician"),
  @("Sarah","Mitchell","Marketing","Marketing Manager"),
  @("Emily","Chen","Marketing","Content Designer"),
  @("James","Carter","Sales","Sales Lead"),
  @("Maria","Lopez","Sales","Account Executive"),
  @("Aisha","Khan","HR","HR Manager"),
  @("Fatima","Noor","HR","Recruiter"),
  @("Daniel","Lee","Finance","Finance Manager"),
  @("Ryan","Brooks","Finance","Accountant")
)
foreach ($p in $people) {
  $first,$last,$dept,$title = $p
  $sam = ($first.Substring(0,1) + $last).ToLower()
  New-ADUser -Name "$first $last" -GivenName $first -Surname $last -SamAccountName $sam -UserPrincipalName "$sam@lockwave.local" `
    -Title $title -Department $dept -Company "Lockwave Security" -Path "OU=$dept,$emp" `
    -AccountPassword $pw -Enabled $true -ChangePasswordAtLogon $true
  Add-ADGroupMember -Identity "$dept-Team" -Members $sam
  Write-Host "Created $first $last ($sam) - $title, $dept" -ForegroundColor Green
}
Add-ADGroupMember -Identity "Helpdesk-Operators" -Members "yqamar","ofarooq"

# Separate admin account (least privilege: daily work happens on the normal account)
New-ADUser -Name "Yahya Qamar (Admin)" -SamAccountName "adm-yqamar" -UserPrincipalName "adm-yqamar@lockwave.local" `
  -Path "OU=Admins,$root" -AccountPassword $pw -Enabled $true -ChangePasswordAtLogon $true -Description "Admin account - use only for admin tasks"
Add-ADGroupMember -Identity "Domain Admins" -Members "adm-yqamar"

# Lockout policy: 5 bad passwords = locked for 15 minutes
Set-ADDefaultDomainPasswordPolicy -Identity lockwave.local -LockoutThreshold 5 -LockoutDuration 00:15:00 -LockoutObservationWindow 00:15:00 -MinPasswordLength 10
Write-Host "`nLockwave Security is ready: 5 departments, 10 employees, 6 groups, 1 admin account." -ForegroundColor Cyan
