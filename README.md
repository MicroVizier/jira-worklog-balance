# Jira Worklog Balance

`jira-worklog-balance` is a Python command-line tool that compares the hours you log in Jira with your expected
working hours for the month. It prints a summary in English showing the reporting period, logged time, expected
hours, and the difference.

## How the balance works

The report covers the current month through yesterday in the configured time zone. On the first day of a
month, it covers the entire previous month so you can check the final balance.

By default, the tool expects eight hours per working day and uses the Czech calendar,
which excludes weekends and Czech public holidays.
The tool counts your own worklogs by start time, including work logged on weekends and holidays.

At eight hours per day, 10 working days add up to 80 expected hours. If you logged 82 hours and 30 minutes,
the report shows a balance of `+2 h 30 m (overtime)`. A negative balance is labeled `shortfall`.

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

### Daily working hours

Set `DAILY_WORKING_HOURS` to the number of hours you expect to work each working day. It defaults to `8` when unset.
Use decimal hours with a dot or comma. The value must be greater than zero, at most 24, and equal to a whole
number of minutes. Empty or invalid values stop the script.

For a 7-hour 30-minute day, use `7.5` or `7,5`. Over 10 working days, the expected total is 75 hours.

```bash
export DAILY_WORKING_HOURS=7.5
```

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

- A choice of English or Czech output

## Suggested GitHub topics

`jira`, `python`, `worklog`, `time-tracking`, `cli`, `working-hours`, `public-holidays`

## License

This project is licensed under the [MIT License](LICENSE).
