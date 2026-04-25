# HGTV Smart Home Sweepstakes Automation

Submits daily sweepstakes entries for 3 email addresses across the HGTV and Food Network entry pages.

## Setup

**1. Install dependencies**
```bash
pip3 install -r requirements.txt
playwright install chromium
```

**2. Configure email addresses**
```bash
cp .env.example .env
```
Edit `.env` and fill in the three real email addresses:
```
EMAIL_1=you@example.com
EMAIL_2=wife@example.com
EMAIL_3=mom@example.com
```

**3. Test manually**
```bash
python3 sweepstakes.py
```
Check `logs/entries.log` for results. If any entries show `FAILURE` or `UNCERTAIN`, open the screenshot in `logs/screenshots/` to see what the page looked like.

---

## Schedule with cron (macOS)

First, find your Python path:
```bash
which python3
```

Then open your crontab:
```bash
crontab -e
```

Add this line (replace `/path/to/python3` with the output of `which python3`):
```
0 8 * * * /path/to/python3 /home/user/CSC500/sweepstakes.py >> /home/user/CSC500/logs/cron.log 2>&1
```

This runs every day at 8:00 AM. Verify it was saved:
```bash
crontab -l
```

> **macOS note:** If the script runs silently but produces no log output, go to  
> System Preferences → Privacy & Security → Full Disk Access and add `/usr/sbin/cron`.

---

## Reliable scheduling with launchd (recommended for laptops)

cron may be skipped if your Mac is asleep at 8 AM. A launchd agent will run the script as soon as the machine wakes up if it missed the scheduled time.

Create `~/Library/LaunchAgents/com.user.sweepstakes.plist`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.user.sweepstakes</string>
  <key>ProgramArguments</key>
  <array>
    <string>/path/to/python3</string>
    <string>/home/user/CSC500/sweepstakes.py</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>8</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/home/user/CSC500/logs/cron.log</string>
  <key>StandardErrorPath</key>
  <string>/home/user/CSC500/logs/cron.log</string>
  <key>RunAtLoad</key>
  <false/>
</dict>
</plist>
```

Load it:
```bash
launchctl load ~/Library/LaunchAgents/com.user.sweepstakes.plist
```

---

## Log format

```
2026-04-25T08:01:05 [INFO]    SUCCESS    | HGTV         | ab***@gmail.com
2026-04-25T08:01:12 [INFO]    SUCCESS    | FoodNetwork  | ab***@gmail.com
2026-04-25T08:01:19 [WARNING] UNCERTAIN  | HGTV         | wi***@gmail.com | no confirmation text detected
2026-04-25T08:01:25 [ERROR]   FAILURE    | FoodNetwork  | mo***@gmail.com | ...
```

- **SUCCESS** — confirmation text was detected on the page after submission.
- **UNCERTAIN** — the form was submitted but no confirmation keywords were found. Check the screenshot.
- **FAILURE** — an exception occurred (selector not found, timeout, etc.). A screenshot is saved automatically.
