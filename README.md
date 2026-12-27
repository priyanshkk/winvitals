# WinVitals

**Windows PC health audit & speed report CLI** — read-only, no admin needed, fast.

WinVitals scans your Windows machine and gives a clear health report: CPU/RAM pressure, disk space, startup bloat, heavy processes, temp/cache size, and actionable fix suggestions. Safe by default (report-only).

## Why
- PC slow? Get a clear reason in seconds.
- No shady "optimizer" tweaks — read-only audit with transparent suggestions.
- Single-file Python script, works on stock Windows.

## Features
- System snapshot (OS, uptime, CPU, RAM, disks)
- Top CPU/RAM processes
- Startup app count (registry)
- Temp/cache size estimate
- Disk low-space warnings
- Health score (0-100) + plain-English suggestions
- JSON export (`--json report.json`)

## Quick start
```powershell
git clone https://github.com/priyanshkk/winvitals.git
cd winvitals
python winvitals.py
```

## Usage
```powershell
python winvitals.py                 # human report
python winvitals.py --json out.json # also save JSON
python winvitals.py --top 15        # show top 15 processes
```

## Example output
```text
WinVitals — Windows Health Report
---------------------------------
OS: Windows 11  (uptime 2d 4h)
CPU: 12%  |  RAM: 5.8/8.0 GB (72%)  |  Disk C: 41 GB free
Health score: 74/100 (OK)

Findings:
- [WARN] RAM usage above 70% (72%)
- [WARN] Temp files ~2.3 GB (safe to clean)
- [OK]   Disk C: has enough free space
- [INFO] 9 startup entries

Top RAM processes:
  chrome.exe         820 MB
  opencode-cli.exe   327 MB
```

## Safe by design
- Read-only: does **not** delete, kill, or change system settings.
- No admin required.
- No network calls, no telemetry.

## Roadmap
- [ ] HTML report
- [ ] Optional safe cleanup mode (with confirmation)
- [ ] Startup entry details
- [ ] Battery/thermals

## Contributing
PRs welcome. Keep it safe/read-only by default. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License
[MIT](LICENSE)
