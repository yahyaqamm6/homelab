# Lockwave Security - DC01 setup, part 0
# A domain controller needs an address that never changes, and it is its own DNS server.
# 10.10.10.0/24 is the isolated lab network (Proxmox bridge vmbr1), separate from the home network.

New-NetIPAddress -InterfaceAlias Ethernet -IPAddress 10.10.10.10 -PrefixLength 24 -DefaultGateway 10.10.10.1
Set-DnsClientServerAddress -InterfaceAlias Ethernet -ServerAddresses 127.0.0.1
Get-NetIPAddress -InterfaceAlias Ethernet -AddressFamily IPv4 | Select-Object IPAddress
