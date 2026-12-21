# Jira Worklog Balance

`jira-worklog-balance` is a Python command-line tool that compares the hours you log in Jira with your expected
working hours for the month. It reports the period, logged time, expected hours and balance as English text
or [JSON](#output-format).

## How the balance works

The report covers the current month through yesterday in the configured time zone. On the first day of a
month, it covers the entire previous month so you can check the final balance.

By default, the tool expects eight hours per working day and uses the Czech calendar,
which excludes weekends and Czech public holidays.
The tool counts your own worklogs by start time, including work logged on weekends and holidays.

At eight hours per day, 10 working days add up to 80 expected hours. If you logged 82 hours and 30 minutes,
the report shows a balance of `+2 h 30 m (overtime)`. A negative balance is labeled `shortfall`.

## Quick start

Run the report as a one-shot Docker container (recommended) or directly with Python. Both options require a
Jira account with an API token. Run the commands from the project directory in the same Bash session.

### Configure Jira

Set the full HTTPS URL of your Jira site and your account email. The prompt reads the API token without
displaying it or putting it in your shell history.

```bash
export JIRA_DOMAIN="https://example.atlassian.net"
export JIRA_EMAIL="you@example.com"
read -r -s -p "Jira API token: " JIRA_API_TOKEN
printf '\n'
export JIRA_API_TOKEN
```

Choose one of the following options. To change the output format, calendar, time zone or workday length,
export the [optional settings](#optional-settings) before running the report.

### Run with Docker (recommended)

Build the image once and rebuild it when the code, dependencies or Dockerfile change.

```sh
docker build -t jira-worklog-balance:local .
```

Run this command for each report. Docker passes the exported variables to the container by name.
Unset optional variables keep their application defaults. The container prints the report, exits and
is removed automatically. The image stays available for the next run.

```sh
docker run --rm --read-only \
  -e JIRA_DOMAIN -e JIRA_EMAIL -e JIRA_API_TOKEN \
  -e COUNTRY -e SUBDIVISION -e TIMEZONE -e DAILY_WORKING_HOURS -e OUTPUT_FORMAT \
  jira-worklog-balance:local
```

### Run directly with Python

On macOS or Linux, use Python 3.11 or later with time zone data for your chosen zone.
Create a virtual environment and install the dependencies once.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Run this command for each report.

```sh
.venv/bin/python main.py
```

### Clear the token

After using either method, remove the token from your shell.

```sh
unset JIRA_API_TOKEN
```

## Optional settings

Both methods read configuration from environment variables. The script does not load `.env` files automatically.

### Output format

The default `OUTPUT_FORMAT=text` prints an English summary. For JSON, set the following variable
before running the report with Docker or Python.

```sh
export OUTPUT_FORMAT=json
```

In JSON mode, a successful run writes one JSON object to standard output. Errors go to standard error
and return a nonzero exit code. An empty or unsupported format stops the script before it contacts Jira.
Use `unset OUTPUT_FORMAT` to restore the default.

Each report gets a new UUID v4 (`id`) and a UTC creation time (`generatedAt`). The fixed `source` value
identifies the application without exposing your Jira site or account.

The `period` dates are inclusive and use `calendar.timezone`. All durations are integer seconds.
`calendar.subdivision` is `null` for a national calendar. A negative `summary.balanceSeconds` means a shortfall.

If you use the earlier flat JSON, update your field paths even though `schemaVersion` remains `1`.
Calendar settings moved under `calendar` and calculated totals under `summary`.
For example, use `jq '.summary.balanceSeconds'` instead of `jq '.balanceSeconds'`.

```json
{
  "schemaVersion": 1,
  "id": "86eb3298-2b44-4c36-b170-2d514963dbfb",
  "source": "urn:jira-worklog-balance",
  "generatedAt": "2026-12-21T07:30:00Z",
  "period": {"start": "2026-12-01", "end": "2026-12-20"},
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
Use the same time zone as your Jira account to avoid missing issues near date boundaries when Jira evaluates
relative dates in the search query.

### Daily working hours

Set `DAILY_WORKING_HOURS` to the number of hours you expect to work each working day. It defaults to `8` when unset.
Use decimal hours with a dot or comma. The value must be greater than zero, at most 24, and equal to a whole
number of minutes. Empty or invalid values stop the script.

For a 7-hour 30-minute day, use `7.5` or `7,5`. Over 10 working days, the expected total is 75 hours.

```bash
export DAILY_WORKING_HOURS=7.5
```

## Planned features

- A choice of English or Czech output

## Suggested GitHub topics

`jira`, `python`, `worklog`, `time-tracking`, `cli`, `working-hours`, `public-holidays`

## License

This project is licensed under the [MIT License](LICENSE).
