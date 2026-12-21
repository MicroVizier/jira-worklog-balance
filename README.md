# Jira Worklog Balance

`jira-worklog-balance` is a Python command-line tool that compares the hours you log in Jira with your expected
working hours for the month. It prints a summary in English showing the reporting period, logged time, expected
hours, and the difference.

## How the balance works

The report covers the current month through yesterday in the configured time zone. On the first day of a
month, it covers the entire previous month so you can check the final balance.

Each working day in the selected calendar counts as eight expected hours. By default, the tool uses the Czech
calendar, which excludes weekends and Czech public holidays.
The tool counts your own worklogs by start time, including work logged on weekends and holidays.

For example, if the period contains 10 working days and you logged 82 hours and 30 minutes, the expected
total is 80 hours. The report shows a balance of `+2 h 30 m (overtime)`. A negative balance is labeled `shortfall`.

## Quick start

You need Python 3.11 or later, time zone data for your chosen zone, and a Jira account with an API token.

From the project directory on macOS or Linux, create a virtual environment and install the dependencies.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set these three required environment variables in your shell or IDE run configuration.
The script does not load `.env` files automatically.

- `JIRA_DOMAIN` — Full Jira site URL, including HTTPS, such as `https://example.atlassian.net`.
- `JIRA_EMAIL` — Email address associated with your Jira account.
- `JIRA_API_TOKEN` — API token for that account.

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

### Run the report

The following Bash example prompts for the token without displaying it or including it in the command history.
Replace the example URL and email address with your own.

```bash
export JIRA_DOMAIN="https://example.atlassian.net"
export JIRA_EMAIL="you@example.com"
read -r -s -p "Jira API token: " JIRA_API_TOKEN
printf '\n'
export JIRA_API_TOKEN
python main.py
unset JIRA_API_TOKEN
```

## Planned features

- Configurable daily working hours
- A choice of English or Czech output

## Suggested GitHub topics

`jira`, `python`, `worklog`, `time-tracking`, `cli`, `working-hours`, `public-holidays`
