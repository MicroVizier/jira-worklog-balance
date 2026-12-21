# Jira Worklog Balance

`jira-worklog-balance` is a Python command-line tool that compares the hours you log in Jira with your expected
working hours for the month. It prints a summary in Czech showing the reporting period, logged time, expected
hours, and the difference.

## How the balance works

The report covers the current month through yesterday in the `Europe/Prague` time zone. On the first day of a
month, it covers the entire previous month so you can check the final balance.

Each Monday through Friday counts as eight expected hours unless it falls on a Czech public holiday.
The tool counts your own worklogs by start time, including work logged on weekends and holidays.

For example, if the period contains 10 working days and you logged 82 hours and 30 minutes, the expected
total is 80 hours. The report shows a balance of `+2 h 30 m (přesčas)`. A negative balance is labeled `manko`.

## Quick start

You need Python 3.9 or later, system time zone data for `Europe/Prague`, and a Jira account with an API token.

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

- Public holiday calendars for additional countries
- Configurable time zone and daily working hours
- A choice of English or Czech output

## Suggested GitHub topics

`jira`, `python`, `worklog`, `time-tracking`, `cli`, `working-hours`, `public-holidays`
