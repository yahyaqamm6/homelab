# Home Lab: Virtualized IT & Help Desk Environment

I turned my old gaming PC into a Proxmox server that runs a small company network, **Lockwave Security** (a fictional company), so I can practice real IT support and security work outside of class.

**What it does:**
- Runs a **Windows Server 2022 Active Directory domain** with departments, employees, security groups and a lockout policy
- **Creates realistic help desk tickets by itself** (lockouts, disabled accounts, forgotten passwords, access requests, new hires), buzzes my phone, and **checks whether I actually fixed them**
- Hosts Docker apps, automations and a live dashboard on the server's own monitor
- Backs itself up every week, and I tested a full restore

![Active Directory](screenshots/active-directory.png)

---

## Architecture

```mermaid
flowchart LR
    subgraph HOME["Home network"]
        PHONE["Phone<br/>ntfy alerts"]
        MAC["Laptop"]
    end

    subgraph PVE["Proxmox VE host (old gaming PC)"]
        KIOSK["Kiosk monitor<br/>Chromium + cage"]
        HD["Help desk simulator<br/>Python service"]
        BK[("Second SSD<br/>backups + ISOs")]

        subgraph VM100["Ubuntu Server VM"]
            DOCKER["Docker:<br/>Homarr dashboard<br/>n8n automations<br/>Jellyfin<br/>Samba share"]
        end

        subgraph LAB["Isolated lab network 10.10.10.0/24"]
            DC01["DC01<br/>Windows Server 2022<br/>AD DS + DNS<br/>lockwave.local"]
        end
    end

    HD -- "WinRM (least-privilege svc account)" --> DC01
    HD -- "urgent alert + On my way button" --> PHONE
    KIOSK -- "shows dashboard + open tickets" --> DOCKER
    DOCKER -- "morning briefing, reminders, error alerts" --> PHONE
    VM100 -. "weekly vzdump" .-> BK
```

| Part | What it runs | Why |
|---|---|---|
| **Proxmox VE** | Hypervisor on an i5-10400F, 8 GB RAM, NVMe + second SSD | One PC acts as several computers |
| **Ubuntu Server VM** | Docker: Homarr, n8n, Jellyfin; Samba file share | Services and automations |
| **DC01** | Windows Server 2022, AD DS, DNS | The company's domain controller |
| **vmbr1** | Isolated virtual network, no physical port | The lab can't touch devices on my home network |
| **bigstorage** | Second SSD for ISOs and backups | Keeps big files off the system drive |

---

## Active Directory: Lockwave Security

- Domain `lockwave.local`, with OUs for **IT, Sales, Marketing, HR and Finance**
- 10 fictional employees, each with a title and department, plus one security group per team
- **Account lockout policy:** 5 bad passwords locks the account for 15 minutes
- **Least privilege:** my daily account is separate from my admin account (`adm-yqamar`)
- New employees must change their password at first logon

Setup scripts: [`scripts/active-directory/`](scripts/active-directory)

---

## Help Desk Simulator

A Python service ([`helpdesk-simulator/ticketd.py`](helpdesk-simulator/ticketd.py)) running on the Proxmox host:

1. **Creates a real problem** for a random employee over WinRM: locks them out, disables them, removes their access, or files a new-hire request
2. **Pages me** with an urgent ntfy push notification, and keeps buzzing every 2 minutes until I tap **"On my way"**
3. **Shows the ticket** on the dashboard; clicking it opens DC01's console on the monitor
4. **Checks Active Directory every 30 seconds** and closes the ticket only when it's actually fixed, then logs my solve time

| Ticket type | What I have to do |
|---|---|
| Account locked out | Verify the user, unlock the account |
| Disabled after leave | Re-enable the account |
| Forgot password | Reset it and force a change at next logon |
| Access request | Add the user to the right security group |
| New hire | Create the account in the right OU and group |

It connects as `svc-helpdesk`, a service account in **Account Operators** (it can manage employees but not admins), instead of using an admin login.

---

## Automations (n8n)

| Workflow | Trigger | Result |
|---|---|---|
| Morning briefing | Every day, 8 AM | Weather, today's workout, top cyber news → phone |
| Payment reminder | 4th–5th of each month | Client invoice reminder → phone |
| Weekly content plan | Sundays, 6 PM | Checklist → phone |
| Today's workout | Webhook | Feeds the dashboard tile |
| **Error alert** | Any workflow fails | Workflow name, failed step and error → urgent alert |

---

## Backups

- Weekly `vzdump` snapshot backups to the second SSD, keeping the last 4
- **Restore tested:** restored the latest backup as a throwaway VM, confirmed it booted, then deleted it

Commands: [`scripts/proxmox/setup-notes.sh`](scripts/proxmox/setup-notes.sh)

---

## Dashboard

![Dashboard](screenshots/dashboard.png)

A Homarr board runs full screen on the server's monitor (Chromium in kiosk mode, auto-login, nightly refresh). It shows apps, weather, news, today's workout and **open help desk tickets**.

![Proxmox](screenshots/proxmox.png)

---

## What I learned

Most of the learning happened when something broke. The [troubleshooting log](docs/troubleshooting-log.md) covers each issue and how I narrowed it down: WinRM permissions on a domain controller, a macOS privacy setting blocking Chrome, a console that garbled keystrokes, timing bugs, and more.

## Next steps

- **SIEM:** forward DC01's security logs to a SIEM and build detections for failed logons and lockouts (needs a RAM upgrade)
- **Security lab:** Kali on the isolated network to generate attacks, then detect and document them
- **Windows client** joined to the domain for Group Policy practice
