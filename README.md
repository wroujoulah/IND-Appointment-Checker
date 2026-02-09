# IND Appointment Checker

A small CLI tool that checks the Dutch **IND** (Immigration and Naturalisation Service) desk for available appointment slots and can notify you via **Telegram** when slots appear within your chosen date and time range.

No `pip install` required — uses only Python’s standard library (Python 3.10+).

---

## Features

- Fetches available IND appointment slots (document collection, `DOC` product).
- Filters by **date range** and **time of day** (e.g. only 09:00–17:00).
- Optional **minimum slots per day** (e.g. notify only when at least 2 slots on one day).
- Supports **multiple persons** (e.g. family appointment).
- Sends a short summary to **Telegram** when matching slots are found.
- Config via JSON file and/or environment variables.

---

## Quick start

### 1. Telegram bot (one-time)

- In Telegram, open [@BotFather](https://t.me/BotFather), send `/newbot`, follow the steps, and copy the **bot token**.
- Get your **chat ID** (e.g. message [@userinfobot](https://t.me/userinfobot) or use another method).

### 2. Config

Copy the example config and edit with your values:

```bash
cp config.example.json config.json
```

Edit `config.json`:

| Option | Description |
|--------|-------------|
| `telegram_bot_token` | From BotFather |
| `telegram_chat_id` | Your Telegram chat ID |
| `date_from` / `date_to` | Only notify for slots in this range (YYYY-MM-DD). Empty = all dates. |
| `persons` | Number of persons for the appointment (default: 1) |
| `min_slots_per_day` | Notify only if at least one day has this many slots (default: 1) |
| `time_from` / `time_to` | Only consider slots in this time range (24h, e.g. `"09:00"`, `"17:00"`). Empty = any time. |

### 3. Run

```bash
python3 check_ind.py
```

If slots exist and match your filters, you get a summary in the terminal and a Telegram message.

### 4. Run on a schedule

Example: every 10 minutes:

```bash
while true; do python3 check_ind.py; sleep 600; done
```

Or with cron (e.g. every 15 minutes):

```cron
*/15 * * * * cd /path/to/ind-appo-checker && python3 check_ind.py
```

---

## Config file location

- **Default:** `config.json` in the current working directory.
- **Override:**  
  - `IND_CONFIG=/path/to/config.json python3 check_ind.py`  
  - or `python3 check_ind.py --config /path/to/config.json`
- **Env overrides:** `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` override the config file.

---

## Running with Docker

Build the image:

```bash
docker build -t ind-appo-checker .
```

Run once (mount your config):

```bash
docker run --rm -v "$(pwd)/config.json:/app/config.json" ind-appo-checker
```

Run on a schedule (e.g. every 10 minutes) in the background:

```bash
docker run -d --name ind-checker \
  -v "$(pwd)/config.json:/app/config.json" \
  --entrypoint sh \
  ind-appo-checker \
  -c "while true; do python3 check_ind.py; sleep 600; done"
```

Using env vars instead of a config file:

```bash
docker run --rm \
  -e TELEGRAM_BOT_TOKEN=your_token \
  -e TELEGRAM_CHAT_ID=your_chat_id \
  -e IND_CONFIG=/dev/null \
  ind-appo-checker
```

(You can still mount a config file and override only token/chat_id with env vars.)

---

## Requirements

- **Python:** 3.10 or newer (for `str | None` type hints; can be relaxed to 3.8 with `from __future__ import annotations` if you need older support).
- **Network:** Access to `oap.ind.nl` and `api.telegram.org`.

---

## License

MIT — see [LICENSE](LICENSE).
