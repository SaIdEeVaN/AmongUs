# Discord Setup Sheet (Pre-Event & Staff Coordination)

> **Important:** Live coding rounds run **offline on the venue LAN**. Discord is for **pre-event organizer coordination, announcements before doors open, and post-event follow-up**—never as a dependency during a round, and never for team PINs, secrets, contact details, or sealed roles.

## 1. Roles and permissions

| Role | Who | Can see |
| --- | --- | --- |
| `Head GM` | Event lead / Admin | All channels |
| `Tech` | Server, LAN, standby, laptop setup team | Tech + all zone channels + public |
| `Judge` | 2 judges | Judges + disputes + announcements (no leaking roles aloud) |
| `MC` | Stage host | MC cues + announcements (no spoiler role talk) |
| `Moderator` | 1 per zone (`mod1`..`mod8`), not playing | Own zone desk + staff coordination |
| `Volunteer` | Registration & floaters | Registration + floor help + announcements |
| `Participant` | Registered teams (pre-event only) | Welcome, rules, FAQ, announcements, pre-event help |

Lock `@everyone` permissions:
- Turn **OFF** `Send Messages` in `#announcements`, `#rules`, `#scoring`.
- Turn **OFF** `Create Instant Invite`, `Mention @everyone`, and `Manage Threads` for participants.
- Turn **ON** 2FA requirement for moderation actions (Server Settings → Safety Setup).

## 2. Channel layout

**PUBLIC (Pre-event / Post-event)**
- `#welcome` — event overview, date, venue, reporting time (read-only)
- `#rules` — link to published rules and scoring table (`docs/DECISIONS.md` section 3) (read-only)
- `#announcements` — schedule updates, laptop prep reminders (read-only)
- `#laptop-prep-help` — help installing Python 3.12, Git, VS Code offline before T-1
- `#feedback` — post-event feedback form and photos

**STAFF ONLY (Private category — deny `@everyone`)**
- `#staff-general` — shift check-ins, timeline reminders
- `#tech-ops` — server health, standby sync status, `ship doctor` summary (no secrets!)
- `#mc-cues` — round start cues, chaos card calls, break timing
- `#disputes-judges` — dispute escalation notes (reference team codes like `T07`, not personal contact info)
- `#zone-1` .. `#zone-5` (add `#zone-6`..`#zone-8` if using more than 5 zones) — one private text channel per moderator desk
- Voice: `Tech Desk`, `Judges Room`, `Zone Check-in`

## 3. Never post in Discord

- Team PINs, `secrets.json`, staff passwords, or `roles_sealed_*.json`
- Hidden tests, solutions, sabotage patches, or the private content pack
- Participant phone numbers, emails, or `registrations.csv`
- Role spoilers (`T05 is Impostor`) before the reveal wall finishes

## 4. Event-day cutoff checklist

- [ ] At T-1 day: post final reporting time, laptop checklist, and "no internet during rounds" reminder in `#announcements`.
- [ ] On event morning: keep phones/Discord away from participant tables.
- [ ] For live issues during rounds, use the in-person radio/runner + `/mod` + `/admin` (never rely on Discord reaching the venue LAN).
- [ ] After T+1 day: publish final winners (only after judges verify top five), post feedback form, then archive staff channels.
