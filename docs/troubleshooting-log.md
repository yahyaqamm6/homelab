# Troubleshooting Log

Real problems I hit while building this lab, how I narrowed each one down, and the fix.

---

### 1. WinRM "Access is denied" for the service account
**Symptom:** The help desk simulator's service account (`svc-helpdesk`) authenticated to DC01 over WinRM, but every command returned `WSManFaultError: Access is denied`.

**Diagnosis:** Authentication worked (a wrong password gives a different error), so it was an **authorization** problem. I checked WinRM's root permission list:
```powershell
(Get-Item WSMan:/localhost/Service/RootSDDL).Value
# O:NSG:BAD:P(A;;GA;;;BA)(A;;GR;;;IU)S:...
```
Only Built-in Administrators (`BA`) and Interactive Users (`IU`) were allowed. **Remote Management Users was missing** on the domain controller.

**Fix:** I added the Remote Management Users SID (`S-1-5-32-580`) to the RootSDDL instead of making the service account an administrator, which keeps it least-privilege.

---

### 2. Browser could not reach the server, but the phone could
**Symptom:** From my Mac, Chrome showed `ERR_ADDRESS_UNREACHABLE` for every server address, while my phone loaded the same pages fine.

**Diagnosis (layer by layer):**
- Mac Wi-Fi: same network and subnet as the server → OK
- `ping` the Proxmox host from Terminal → **3/3 replies** → network OK
- Router page in Chrome → loads → Chrome can reach the LAN

So the network was fine. Only Chrome was blocked from reaching specific local devices.

**Fix:** macOS **Privacy & Security → Local Network** permission for Google Chrome had been turned off (likely after a Chrome update). Turning it back on fixed it.

---

### 3. Console garbled every Shift character
**Symptom:** Typing into the Windows VM through the browser console (noVNC) turned `$` into `4`, `|` into `\`, and `"` into `'`. PowerShell commands were unusable.

**Fix:** I wrote [`vmtype.py`](../scripts/proxmox/vmtype.py), which sends keystrokes through the hypervisor (`qm sendkey`) and maps each character to the correct key or Shift combination. Then, to avoid typing long scripts at all, the domain controller downloaded setup scripts from the Proxmox host over the isolated lab network.

---

### 4. Monitor showed a broken dashboard tile after a reboot
**Symptom:** After a power cycle, the kiosk dashboard loaded, but the workout tile (served by n8n) was empty.

**Diagnosis:** The kiosk browser started before the n8n container was ready, so the iframe got no response.

**Fix:** The kiosk start script now waits until **both** the dashboard and the help desk service respond before opening the browser.

---

### 5. Help desk ticket closed itself instantly ("solved in 0 min")
**Symptom:** The first simulated lockout ticket was marked fixed seconds after it was created.

**Diagnosis:** Running the same lockout step by hand worked (`LockedOut = True`), so the logic was right. It was timing: the checker ran too soon after the ticket was created.

**Fix:** After causing a lockout, the simulator now verifies the account is actually locked (and retries if not). The checker also ignores tickets less than 60 seconds old.

---

### 6. "401 No ticket" when opening a ticket from the dashboard
**Symptom:** Clicking a ticket on the kiosk opened an error page instead of the DC01 console.

**Diagnosis:** In Proxmox, a "ticket" is the login session. The link went straight to the console URL, which skipped the login page.

**Fix:** Ticket links now open the normal Proxmox interface with DC01's console tab selected, so it asks for a login first. A second bug (pressing Back bounced me right back to the console) was fixed by using `location.replace()` so the redirect is not saved in the browser history.

---

### 7. n8n would not attach the error-alert workflow
**Symptom:** Setting an error workflow on my automations failed with `The selected error workflow has no published version`.

**Fix:** Order matters: I published the alert workflow first, then linked the other workflows to it.
