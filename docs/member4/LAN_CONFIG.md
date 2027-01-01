# LAN Configuration Sheet (Offline Venue Network)

Target capacity: **60–70 team laptops** (up to 76 with spares) + **5–8 moderators** + **Admin / MC / 2 Judges / Projector**.

> **Golden rule:** Disconnect the router's **WAN / internet uplink** before rounds start. All portal assets, fonts, artwork, and in-browser Python (`Pyodide`) are served locally by the game server, so teams need zero internet.

## 1. Static IP and subnet plan

| Device / Group | IP Address | Notes |
| --- | --- | --- |
| Venue Router / Switch Gateway | `192.168.1.1` | Subnet `255.255.255.0` (`/24`), DHCP enabled, **WAN unplugged** |
| Primary Game Server | `192.168.1.10` | **Static IP** (wired Ethernet only). Port `8000/tcp` |
| Standby Game Server | `192.168.1.11` | **Static IP** (wired Ethernet only). Ready for failover |
| Projector Laptop | `192.168.1.12` | Reserved IP (wired preferred) |
| Staff / Moderators (`mod1`..`mod8`, Admin, MC, Judges) | `192.168.1.20–192.168.1.39` | Reserved DHCP range (wired preferred) |
| Team Laptops (T01–T70 + 6 spares) | `192.168.1.100–192.168.1.220` | DHCP pool, lease time **12 hours** |

If your venue uses another subnet (for example `10.10.0.0/24`), update the server address on printed team cards and `ship login --server http://<SERVER_IP>:8000`.

## 2. Physical wiring and power

- Connect **Primary Server**, **Standby Server**, and **Projector** by Ethernet directly to the main gigabit switch (disable Wi-Fi on the servers).
- Plug **Router/Switch**, **Primary Server**, and **Standby Server** into separate power strips / UPS units if available.
- Label spare Ethernet cables, USB drives (`R1`–`R5`, `BACKUP`, `DOCTOR`), and power adapters before doors open.
- Keep `secrets.json` on a **separate** protected drive, never on the shared LAN folder or team-facing USB sticks.

## 3. Firewall and OS settings on Primary & Standby

- Allow inbound **TCP port 8000** only on the **Private / LAN** network profile:
  ```powershell
  New-NetFirewallRule -DisplayName "AmongUs LAN 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
  ```
- Disable sleep, hibernation, and automatic OS updates on both servers for the entire event day.
- Set `AMONGUS_TRUST_PROXY=0` (default) on a LAN — never enable proxy header trust without a real reverse proxy.
- Do **not** run two servers on the same IP or against separate live databases.

## 4. Clock sync (limit: under 1 second drift)

`ship doctor` flags any laptop whose clock drifts by **1.0 second or more** from the server.
- Before unplugging WAN (T-1 morning), sync time on Primary, Standby, and team laptops.
- Alternatively, configure the venue router as a local NTP server on `192.168.1.1` if supported.
- Re-check drift with `ship doctor` during morning setup.

## 5. Verification checklist (T-1 / event morning)

- [ ] From one team laptop, `http://192.168.1.10:8000/api/ready` returns `{"ready": true, ...}` (HTTP 200).
- [ ] From one team laptop, `http://192.168.1.10:8000/projector` loads with no missing fonts/images.
- [ ] Confirm internet is unreachable (`ping 1.1.1.1` fails / `ship doctor --strict` passes `no internet`).
- [ ] Confirm Primary and Standby are both on wired Ethernet with Wi-Fi off.
- [ ] Run the load check from a **separate** laptop against a throw-away rehearsal event (`docs/RUNBOOK.md` section 3).
- [ ] Verify backup USB copy (`ops/sync_usb_backup.py`) writes `event-latest.sqlite` every 60 seconds.

## 6. Failover IP swap procedure

1. Confirm Primary (`192.168.1.10`) is stopped or **physically unplugged** from Ethernet.
2. On Standby, run `ops/failover.py --primary-url http://192.168.1.10:8000 ...` (refuses if Primary still answers).
3. Either reassign Standby's static IP to `192.168.1.10` **or** announce the new URL `http://192.168.1.11:8000` and update the projector.
4. Check `/admin` (workspaces, pending uploads, paused round) before resuming the clock.
5. Ask teams and staff to sign in again (`ship login` on laptop clients).

## 7. Quick troubleshooting

| Symptom | Check first |
| --- | --- |
| Laptop cannot open `:8000` | Ethernet/Wi-Fi connected to venue LAN? Correct subnet IP (`ipconfig`)? Windows Firewall rule active on Primary? |
| `ship doctor` fails `clock` | Clock drift ≥ 1 s — reset laptop time to match Primary server. |
| `ship doctor` warns `no internet` | Router WAN cable still plugged in, or mobile hotspot turned on. |
| Slow portal / timeouts | Check Task Manager / CPU on Primary, check switch uplink cables, confirm no laptop is looping requests. |
