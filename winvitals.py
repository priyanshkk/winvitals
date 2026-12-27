#!/usr/bin/env python3
"""WinVitals - read-only Windows PC health audit CLI.

No admin rights, no telemetry, no destructive actions.
"""

import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
from datetime import datetime


def _ps(cmd, timeout=20):
    """Run a read-only PowerShell one-liner and return stripped stdout."""
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
        )
        return result.stdout.strip()
    except Exception:
        return ""


def get_os():
    name = _ps("(Get-CimInstance Win32_OperatingSystem).Caption")
    if name:
        return name
    return "Windows {} ({})".format(platform.release(), platform.version())


def get_uptime():
    try:
        seconds = int(ctypes.windll.kernel32.GetTickCount64() / 1000)
        days, rem = divmod(seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        return "{}d {}h {}m".format(days, hours, minutes)
    except Exception:
        return "unknown"


def get_cpu():
    raw = _ps("(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average")
    try:
        return int(float(raw))
    except Exception:
        return None


def get_ram():
    raw = _ps(
        "Get-CimInstance Win32_OperatingSystem | "
        "Select-Object TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json -Compress"
    )
    try:
        data = json.loads(raw)
        total = int(data["TotalVisibleMemorySize"]) / 1024
        free = int(data["FreePhysicalMemory"]) / 1024
        used = total - free
        pct = round(used * 100 / total) if total else 0
        return {
            "total_mb": round(total),
            "used_mb": round(used),
            "free_mb": round(free),
            "pct": pct,
        }
    except Exception:
        return None


def get_disks():
    disks = []
    for drive in ["C:", "D:", "E:", "F:"]:
        root = drive + "\\"
        if not os.path.exists(root):
            continue
        try:
            usage = shutil.disk_usage(root)
            disks.append(
                {
                    "drive": drive,
                    "total_gb": round(usage.total / 1024 ** 3, 1),
                    "free_gb": round(usage.free / 1024 ** 3, 1),
                    "used_pct": round(usage.used * 100 / usage.total),
                }
            )
        except Exception:
            pass
    return disks


def get_top_processes(n=10):
    cmd = (
        "Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First {} "
        "Name,Id,@{{n='RAM_MB';e={{[math]::Round($_.WorkingSet64/1MB)}}}},"
        "@{{n='CPU_s';e={{[math]::Round($_.CPU,1)}}}} | ConvertTo-Json -Compress"
    ).format(n)
    try:
        data = json.loads(_ps(cmd))
        if isinstance(data, dict):
            data = [data]
        return data if isinstance(data, list) else []
    except Exception:
        return []


def get_startup_count():
    raw = _ps("(Get-CimInstance Win32_StartupCommand | Measure-Object).Count")
    try:
        return int(raw)
    except Exception:
        return None


def get_temp_size_mb(max_files=40000):
    tmp = os.environ.get("TEMP", os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp"))
    total = 0
    seen = 0
    for root, _, files in os.walk(tmp):
        for name in files:
            if seen >= max_files:
                return round(total / 1024 / 1024, 1)
            try:
                total += os.path.getsize(os.path.join(root, name))
                seen += 1
            except Exception:
                pass
    return round(total / 1024 / 1024, 1)


def score_report(ram, disks, temp_mb, cpu):
    score = 100
    findings = []

    if ram:
        if ram["pct"] >= 85:
            score -= 20
            findings.append(("WARN", "RAM usage high ({}%) - close heavy apps".format(ram["pct"])))
        elif ram["pct"] >= 70:
            score -= 10
            findings.append(("WARN", "RAM usage above 70% ({}%)".format(ram["pct"])))
        else:
            findings.append(("OK", "RAM usage healthy ({}%)".format(ram["pct"])))

    for disk in disks:
        free = disk["free_gb"]
        if free < 10:
            score -= 20
            findings.append(("WARN", "Disk {} very low space ({} GB free)".format(disk["drive"], free)))
        elif free < 25:
            score -= 10
            findings.append(("WARN", "Disk {} getting low ({} GB free)".format(disk["drive"], free)))
        else:
            findings.append(("OK", "Disk {} has enough free space ({} GB free)".format(disk["drive"], free)))

    if temp_mb is not None:
        if temp_mb > 2048:
            score -= 10
            findings.append(("WARN", "Temp files large (~{} GB) - safe to clean".format(round(temp_mb / 1024, 1))))
        elif temp_mb > 512:
            score -= 5
            findings.append(("INFO", "Temp files moderate (~{} MB)".format(temp_mb)))
        else:
            findings.append(("OK", "Temp files small (~{} MB)".format(temp_mb)))

    if cpu is not None:
        if cpu >= 90:
            score -= 15
            findings.append(("WARN", "CPU load high right now ({}%)".format(cpu)))
        elif cpu >= 70:
            score -= 5
            findings.append(("INFO", "CPU load moderate ({}%)".format(cpu)))
        else:
            findings.append(("OK", "CPU load normal ({}%)".format(cpu)))

    score = max(0, min(100, score))
    label = "GOOD" if score >= 80 else "OK" if score >= 60 else "NEEDS ATTENTION"
    return score, label, findings


def main():
    parser = argparse.ArgumentParser(description="WinVitals - Windows PC health audit (read-only)")
    parser.add_argument("--json", dest="json_out", help="Save the full report as JSON to this path")
    parser.add_argument("--top", type=int, default=10, help="Number of top RAM processes to show (default 10)")
    args = parser.parse_args()

    os_name = get_os()
    uptime = get_uptime()
    cpu = get_cpu()
    ram = get_ram()
    disks = get_disks()
    procs = get_top_processes(max(1, min(args.top, 50)))
    startup = get_startup_count()
    temp_mb = get_temp_size_mb()
    score, label, findings = score_report(ram, disks, temp_mb, cpu)

    print("WinVitals - Windows Health Report")
    print("-" * 33)
    print("OS: {}  (uptime {})".format(os_name, uptime))
    cpu_s = "{}%".format(cpu) if cpu is not None else "n/a"
    if ram:
        ram_s = "{:.1f}/{:.1f} GB ({}%)".format(ram["used_mb"] / 1024, ram["total_mb"] / 1024, ram["pct"])
    else:
        ram_s = "n/a"
    disk_s = " | ".join("Disk {} {} GB free".format(d["drive"], d["free_gb"]) for d in disks) or "n/a"
    print("CPU: {}  |  RAM: {}  |  {}".format(cpu_s, ram_s, disk_s))
    print("Health score: {}/100 ({})".format(score, label))
    if startup is not None:
        print("Startup entries: {}".format(startup))

    print("")
    print("Findings:")
    for severity, message in findings:
        print("- [{}] {}".format(severity, message))

    print("")
    print("Top {} RAM processes:".format(len(procs)))
    for proc in procs:
        print("  {:<28} {} MB".format(str(proc.get("Name", "?"))[:28], proc.get("RAM_MB", "?")))

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "os": os_name,
        "uptime": uptime,
        "cpu_pct": cpu,
        "ram": ram,
        "disks": disks,
        "startup_entries": startup,
        "temp_mb": temp_mb,
        "score": score,
        "label": label,
        "findings": [{"severity": s, "message": m} for s, m in findings],
        "top_processes": procs,
    }
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print("\nJSON saved: {}".format(args.json_out))


if __name__ == "__main__":
    main()
