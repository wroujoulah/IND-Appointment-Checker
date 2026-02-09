#!/usr/bin/env python3
"""Check IND (Netherlands) for available appointments and notify via Telegram."""

import argparse
import sys
import json
import os
import re
import urllib.request
import urllib.error
import urllib.parse

IND_BASE = "https://oap.ind.nl/oap/api/desks/ZW/slots"
CONFIG_DEFAULT = "config.json"


def load_config(path: str | None = None) -> dict:
    """Load config from JSON file. Env vars override for token/chat_id."""
    config_path = path or os.environ.get("IND_CONFIG", CONFIG_DEFAULT)
    config = {}
    if os.path.isfile(config_path):
        with open(config_path, encoding="utf-8") as f:
            config = json.load(f)
    # Env override for backward compatibility
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        config["telegram_bot_token"] = os.environ["TELEGRAM_BOT_TOKEN"]
    if os.environ.get("TELEGRAM_CHAT_ID"):
        config["telegram_chat_id"] = os.environ["TELEGRAM_CHAT_ID"]
    return config


def fetch_slots(persons: int = 1) -> list:
    """Fetch available slots from IND API for given number of persons."""
    url = f"{IND_BASE}?productKey=DOC&persons={persons}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read().decode()
    if raw.startswith(")]}',"):
        raw = raw[5:]
    data = json.loads(raw)
    if data.get("status") != "OK":
        raise RuntimeError(f"IND returned: {data}")
    return data.get("data") or []


def slots_in_date_range(slots: list, date_from: str, date_to: str) -> list:
    """Return slots whose date is in [date_from, date_to] (inclusive)."""
    if not date_from and not date_to:
        return slots
    in_range = []
    for s in slots:
        d = s.get("date") or ""
        if not d:
            continue
        if date_from and d < date_from:
            continue
        if date_to and d > date_to:
            continue
        in_range.append(s)
    return in_range


def _slot_time_to_hhmm(slot: dict) -> str | None:
    """Extract time from slot as HH:MM (24h), or None if not parseable."""
    # Try explicit time fields first
    for key in ("startTime", "time", "start_time"):
        val = slot.get(key)
        if not val:
            continue
        if isinstance(val, str):
            # "09:30", "09:30:00", or "2025-02-10T09:30:00"
            m = re.match(r"(?:\d{4}-\d{2}-\d{2}[T ])?(\d{1,2}):(\d{2})(?::\d{2})?", val.strip())
            if m:
                return f"{int(m.group(1)):02d}:{m.group(2)}"
    # Date might be ISO with time
    d = slot.get("date") or ""
    if isinstance(d, str) and "T" in d:
        m = re.match(r".*T(\d{1,2}):(\d{2})(?::\d{2})?", d.strip())
        if m:
            return f"{int(m.group(1)):02d}:{m.group(2)}"
    return None


def slots_in_time_range(slots: list, time_from: str, time_to: str) -> list:
    """Return slots whose time is in [time_from, time_to] (inclusive). Times as HH:MM (24h)."""
    if not time_from and not time_to:
        return slots
    t_from = (time_from or "00:00").strip()
    t_to = (time_to or "23:59").strip()
    # Normalize to HH:MM
    if re.match(r"^\d{1,2}:\d{2}$", t_from):
        h, m = t_from.split(":")
        t_from = f"{int(h):02d}:{m}"
    if re.match(r"^\d{1,2}:\d{2}$", t_to):
        h, m = t_to.split(":")
        t_to = f"{int(h):02d}:{m}"
    in_range = []
    for s in slots:
        hhmm = _slot_time_to_hhmm(s)
        if hhmm is None:
            in_range.append(s)  # no time info → include slot
            continue
        if t_from and hhmm < t_from:
            continue
        if t_to and hhmm > t_to:
            continue
        in_range.append(s)
    return in_range


def send_telegram(message: str, token: str | None, chat_id: str | None) -> bool:
    """Send a message via Telegram bot. Returns True on success."""
    if not token or not chat_id:
        print("Set telegram_bot_token and telegram_chat_id in config (or env) for notifications.")
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage?chat_id={chat_id}&text={urllib.parse.quote(message)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=10) as resp:
            return resp.status == 200
    except Exception as e:
        print("Telegram error:", e)
        return False


def main():
    parser = argparse.ArgumentParser(description="Check IND for appointment slots and notify via Telegram.")
    parser.add_argument("--config", "-c", help=f"Config file path (default: {CONFIG_DEFAULT} or IND_CONFIG env)")
    args = parser.parse_args()

    config = load_config(args.config)

    persons = config.get("persons", 1)
    date_from = (config.get("date_from") or "").strip() or None
    date_to = (config.get("date_to") or "").strip() or None
    time_from = (config.get("time_from") or "").strip() or None
    time_to = (config.get("time_to") or "").strip() or None

    try:
        slots = fetch_slots(persons=persons)
    except Exception as e:
        print("IND API error:", e)
        sys.exit(1)

    if not slots:
        print("No slots available.")
        sys.exit(0)

    in_range = slots_in_date_range(slots, date_from or "", date_to or "")
    if date_from or date_to:
        if not in_range:
            print(f"No slots in your date range ({date_from or '…'}–{date_to or '…'}).")
            sys.exit(0)
        slots = in_range

    if time_from or time_to:
        slots = slots_in_time_range(slots, time_from or "", time_to or "")
        if not slots:
            print(f"No slots in your time range ({time_from or '…'}–{time_to or '…'}).")
            sys.exit(0)

    by_date = {}
    for s in slots:
        d = s.get("date", "?")
        by_date[d] = by_date.get(d, 0) + 1

    min_slots_per_day = max(1, int(config.get("min_slots_per_day", 1)))
    days_with_enough = [d for d, n in by_date.items() if n >= min_slots_per_day]
    if not days_with_enough:
        print(f"No day has at least {min_slots_per_day} slot(s).")
        sys.exit(0)

    summary = ", ".join(f"{d}: {n} slots" for d, n in sorted(by_date.items())[:5])
    if len(by_date) > 5:
        summary += f" (+{len(by_date) - 5} more dates)"
    msg = f"IND slots available ({len(slots)} total)\n{summary}\nBook: https://oap.ind.nl/oap/en/#/doc"
    print(msg)
    send_telegram(msg, config.get("telegram_bot_token"), config.get("telegram_chat_id"))


if __name__ == "__main__":
    main()
