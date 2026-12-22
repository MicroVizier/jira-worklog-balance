# <img src="assets/logos/time-gauge.svg" alt="" width="36" height="36" align="absmiddle"> Jira Worklog Balance

![Jira Cloud REST API v3](https://img.shields.io/badge/Jira_Cloud-REST_API_v3-0052CC?logo=jira&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Docker ready](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
[![MIT License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
![Windows, macOS, Linux](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

See how far ahead or behind you are this month, straight from your Jira worklogs.

```console
$ ./run.sh
============================================================
MONTHLY WORKING TIME BALANCE (THROUGH YESTERDAY)
Reporting period:       2026-12-01 – 2026-12-14
Total logged time:      82 h 30 m
Expected working time:  10 days × 8 h = 80 h 00 m
Balance:                +2 h 30 m (overtime)
============================================================
```

[Quick start](#quick-start) · [Run with Python](#run-directly-with-python) · [JSON output](#output-format)

## Features

- ⏱️ **Monthly balance** — See your overtime or shortfall at a glance.
- 📅 **Public holidays** — Exclude national and regional holidays from your expected hours.
- 🌍 **Time zones** — Count each worklog on the date it started in your chosen time zone.
- ⚙️ **Flexible daily hours** — Set your daily target to fit your schedule, even a 7.5-hour day.
- 🐳 **Docker support** — Run the report without installing Python locally.
- 🤖 **JSON output** — Use the report in scripts and automated workflows.

## How the balance works

The report covers the current month through yesterday in the configured time zone. On the first day of a
month, it covers the entire previous month so you can check the final balance.

By default, the tool expects eight hours per working day and uses the Czech calendar,
which excludes weekends and Czech public holidays.
The tool counts your own worklogs by start time, including work logged on weekends and holidays.

A positive balance means overtime. A negative balance shows how much time you're short (`shortfall`).

## Jira compatibility

Jira Worklog Balance uses the **Jira Cloud REST API v3**. It does not support Jira Server or Jira Data Center.

## Quick start

You need a Jira Cloud account with an API token. Run the commands from the project directory.
Use Bash for the Docker examples or [run directly with Python](#run-directly-with-python)
on [Windows](#windows-powershell) or [macOS and Linux](#macos-and-linux).

| Setup                  | Docker (`./run.sh`)        | Python (`main.py`)     |
| ---------------------- | -------------------------- | ---------------------- |
| Docker                 | Installed and running      | Not required           |
| Local Python 3.11+     | Not required               | Required               |
| Local `.venv`          | Not required               | Recommended            |
| Jira credentials       | Prompts for missing values | Environment variables  |
| Jira domain            | Short name or full URL     | Full URL               |

**HTTPS is recommended** to protect your credentials.
If you use `http://`, the tool prints a warning to standard error and continues. Your email and API token
will travel over the network unencrypted.

### Run with Docker (recommended)

With Docker installed and running, you can skip installing Python locally and creating a `.venv` directory.
Run [`run.sh`](run.sh) for each report. It builds `jira-worklog-balance:local` only if the image is missing.

```bash
./run.sh
```

After changing `main.py`, `requirements.txt` or `Dockerfile`, run `./run.sh --rebuild` to rebuild the image
with Docker's cache and run the report. Use `./run.sh --help` to see the available options.

In a terminal, `run.sh` prompts for any missing Jira settings and hides the API token as you type.
For the domain, `example`, `example.atlassian.net` and `https://example.atlassian.net` all resolve to
`https://example.atlassian.net`. You can also pass [optional settings](#optional-settings) for a single run.

```bash
OUTPUT_FORMAT=json ./run.sh
```

During a build, Docker may pull the base image. To run the report, `run.sh` uses only the local application image.
Docker removes the read-only container after each run and keeps the image.

### Configure Jira

For non-interactive use of `run.sh`, manual Docker runs or direct Python runs in Bash, export all three variables
in the same shell you use to run the report. Use the full Jira URL because only `run.sh` expands short names.
The prompt reads the API token without displaying it or putting it in your shell history.

```bash
export JIRA_DOMAIN="https://example.atlassian.net"
export JIRA_EMAIL="you@example.com"
read -r -s -p "Jira API token: " JIRA_API_TOKEN
printf '\n'
export JIRA_API_TOKEN
```

### Run Docker manually

After exporting the Jira settings, build the image and run the report.
Docker passes the exported variables to the container by name.

```sh
docker build --load -t jira-worklog-balance:local .
docker run --pull=never --rm --read-only \
  -e JIRA_DOMAIN -e JIRA_EMAIL -e JIRA_API_TOKEN \
  -e COUNTRY -e SUBDIVISION -e TIMEZONE -e DAILY_WORKING_HOURS -e OUTPUT_FORMAT \
  jira-worklog-balance:local
```

### Run directly with Python

Git ignores `.venv`, so the repository doesn't include the virtual environment. After cloning the repository
or deleting `.venv`, follow the setup steps for your platform to recreate it and install the dependencies.

#### Windows (PowerShell)

Open PowerShell in the project directory. Check that `py -3` selects Python 3.11 or later.
Create the virtual environment once and install the dependencies, including `tzdata` for time zone support.

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt tzdata
```

Replace the example URL and email with your Jira details. Set them once per PowerShell session.

```powershell
$env:JIRA_DOMAIN = "https://example.atlassian.net"
$env:JIRA_EMAIL = "you@example.com"
```

Run this block for each report. The prompt hides your API token. The `finally` block removes it from the
PowerShell environment even if the report fails.

```powershell
$token = Read-Host "Jira API token" -AsSecureString
try {
    $env:JIRA_API_TOKEN = [System.Net.NetworkCredential]::new("", $token).Password
    .\.venv\Scripts\python.exe main.py
} finally {
    Remove-Item Env:JIRA_API_TOKEN -ErrorAction SilentlyContinue
    $token.Dispose()
}
```

#### macOS and Linux

Use a system with time zone data for your chosen zone. Check that `python3` selects Python 3.11 or later.

```sh
python3 --version
```

If `python3` is older than 3.11, use the command or path for a newer Python installation
(for example, `python3.13`) in place of `python3` when creating the virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

[Configure Jira](#configure-jira) in Bash, then run each report directly without activating the environment.

```sh
.venv/bin/python main.py
```

Alternatively, activate the environment in your current shell and use `python main.py` for each report.
Run `deactivate` when you're done.

```bash
source .venv/bin/activate
python main.py
deactivate
```

### Clear the token

If you exported the token in Bash, remove it when you finish. A token entered at the `run.sh` prompt
only applies to that run.

```sh
unset JIRA_API_TOKEN
```

## Optional settings

Export optional settings before running the report. Neither `run.sh` nor `main.py` loads `.env` files automatically.

### Output format

The default `OUTPUT_FORMAT=text` prints an English summary. For JSON, set the following variable
before running the report with Docker or Python.

```sh
export OUTPUT_FORMAT=json
```

In JSON mode, a successful run writes one JSON object to standard output. Errors go to standard error
and return a nonzero exit code. An empty or unsupported format stops the script before it contacts Jira.
Use `unset OUTPUT_FORMAT` to restore the default.

When standard output is a terminal and `jq` is installed, `run.sh` uses it to format the JSON.
Without `jq` or when piping or redirecting output, the JSON stays on one line.
Docker build messages go to standard error.

Each report gets a new UUID v4 (`id`) and a UTC creation time (`generatedAt`). The fixed `source` value
identifies the application.

`user.accountId` identifies the authenticated Jira user whose worklogs the report covers.
`user.displayName` contains their display name or `null` if Jira omits it.
The report omits the email field. Check the user details before sharing the JSON.

The `period` dates are inclusive and use `calendar.timezone`.
`period.days` counts all calendar days, including weekends and holidays.
`summary.workingDays` counts only working days in the configured calendar.
`period.isFullMonth` is `true` when the report covers an entire calendar month.
`calendar.subdivision` is `null` for a national calendar.

Work time is measured in whole seconds. A negative `summary.balanceSeconds` means a shortfall.

If you use the earlier flat JSON, update your field paths even though `schemaVersion` remains `1`.
Calendar settings moved under `calendar` and calculated totals under `summary`.
For example, use `jq '.summary.balanceSeconds'` instead of `jq '.balanceSeconds'`.

```json
{
  "schemaVersion": 1,
  "id": "86eb3298-2b44-4c36-b170-2d514963dbfb",
  "source": "urn:jira-worklog-balance",
  "generatedAt": "2026-12-21T07:30:00Z",
  "user": {
    "accountId": "example-account-id",
    "displayName": "Jan Novák"
  },
  "period": {
    "start": "2026-12-01",
    "end": "2026-12-20",
    "days": 20,
    "isFullMonth": false
  },
  "calendar": {
    "timezone": "Europe/Prague",
    "country": "CZ",
    "subdivision": null,
    "dailyWorkingSeconds": 28800
  },
  "summary": {
    "workingDays": 14,
    "expectedSeconds": 403200,
    "loggedSeconds": 383400,
    "balanceSeconds": -19800
  }
}
```

### Calendar and time zone

Set `COUNTRY` to a two-letter country code (default `CZ`). For regional holidays, set `SUBDIVISION` to a
subdivision code supported by [holidays](https://holidays.readthedocs.io/en/latest/). Leave it unset or empty
for the national calendar. Unsupported codes stop the script with an error.

For example, to use Bavaria's public holidays and Berlin time, run these commands before starting the report.

```bash
export COUNTRY=DE
export SUBDIVISION=BY
export TIMEZONE=Europe/Berlin
```

Optionally, set `TIMEZONE` to an IANA time zone name before running the script, for example
`export TIMEZONE="America/New_York"`. If unset, it defaults to `Europe/Prague`. An empty, invalid or unavailable
zone stops the script with an error.

The time zone determines the reporting dates and worklog boundaries. The holiday calendar is independent of it.
To account for time zone differences, the tool searches Jira for issues from two days before the reporting
period through two days after it. It then counts only worklogs that start within the period in `TIMEZONE`.

### Daily working hours

Set `DAILY_WORKING_HOURS` to the number of hours you expect to work each working day. It defaults to `8` when unset.
Use decimal hours with a dot or comma. The value must be greater than zero, at most 24, and equal to a whole
number of minutes. Empty or invalid values stop the script.

For a 7-hour 30-minute day, use `7.5` or `7,5`. Over 10 working days, the expected total is 75 hours.

```bash
export DAILY_WORKING_HOURS=7.5
```

## Suggested GitHub topics

`jira`, `python`, `worklog`, `time-tracking`, `cli`, `working-hours`, `public-holidays`

## License

This project is licensed under the [MIT License](LICENSE).
