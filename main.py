#!/usr/bin/env python3

from datetime import date, datetime, timedelta
from decimal import Decimal
import os
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import holidays
import requests
from requests.auth import HTTPBasicAuth

# --- Jira connection settings ---
for name in ("JIRA_DOMAIN", "JIRA_EMAIL", "JIRA_API_TOKEN"):
    if not os.environ.get(name, "").strip():
        raise SystemExit(f"Missing or empty required environment variable: {name}")

JIRA_DOMAIN = os.environ["JIRA_DOMAIN"].rstrip("/")
JIRA_EMAIL = os.environ["JIRA_EMAIL"]
JIRA_API_TOKEN = os.environ["JIRA_API_TOKEN"]

auth = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
headers = {"Accept": "application/json", "Content-Type": "application/json"}
HTTP_TIMEOUT = (5, 30)  # Seconds to connect and to wait between reads.

TIMEZONE_NAME = os.environ.get("TIMEZONE", "Europe/Prague")
try:
    TIMEZONE = ZoneInfo(TIMEZONE_NAME)
except (ZoneInfoNotFoundError, ValueError):
    raise SystemExit(f"Invalid or unavailable time zone: {TIMEZONE_NAME!r}") from None


# =====================================================================
# 1. WORKING CALENDAR
# =====================================================================
COUNTRY = os.environ.get("COUNTRY", "CZ").strip().upper()
SUBDIVISION = os.environ.get("SUBDIVISION", "").strip() or None

subdivisions = holidays.list_supported_countries().get(COUNTRY)
if subdivisions is None:
    raise SystemExit(f"Unsupported COUNTRY: {COUNTRY!r}")

if SUBDIVISION:
    # Preserve the library's spelling for named regions and uppercase unlisted aliases.
    region_names = {name.casefold(): name for name in subdivisions}
    SUBDIVISION = region_names.get(SUBDIVISION.casefold(), SUBDIVISION.upper())

try:
    calendar = holidays.country_holidays(COUNTRY, subdiv=SUBDIVISION)
except NotImplementedError:
    raise SystemExit(f"Unsupported SUBDIVISION for {COUNTRY}: {SUBDIVISION!r}") from None


def parse_daily_working_hours(value: str) -> int:
    """Convert decimal hours to seconds, requiring an exact number of minutes."""
    hours = value.strip().replace(",", ".")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", hours):
        numerator, denominator = Decimal(hours).as_integer_ratio()
        minutes, remainder = divmod(numerator * 60, denominator)
        if not remainder and 0 < minutes <= 24 * 60:
            return minutes * 60
    raise SystemExit(
        "Invalid DAILY_WORKING_HOURS: use more than 0 and at most 24 hours "
        "in whole minutes (e.g. 8, 7.5 or 7,5)."
    )


DAILY_WORKING_SECONDS = parse_daily_working_hours(os.environ.get("DAILY_WORKING_HOURS", "8"))


def count_working_days(start_date: date, end_date: date) -> int:
    """Count working days in the configured calendar, including both endpoints."""
    if start_date > end_date:
        return 0
    return calendar.get_working_days_count(start_date, end_date)


# =====================================================================
# 2. REPORTING PERIOD AND JIRA REST API
# =====================================================================
def get_current_user_account_id() -> str:
    """Fetch the Jira account ID of the authenticated user."""
    resp = requests.get(
        f"{JIRA_DOMAIN}/rest/api/3/myself", auth=auth, headers=headers, timeout=HTTP_TIMEOUT
    )
    resp.raise_for_status()
    return resp.json()["accountId"]


def get_target_period() -> tuple[date, date]:
    """Return inclusive local dates through yesterday, covering the previous month on the first."""
    yesterday = datetime.now(TIMEZONE).date() - timedelta(days=1)
    return yesterday.replace(day=1), yesterday


def build_worklog_jql(start_date: date, end_date: date) -> str:
    """Find candidate issues even when Jira and the report use different calendar dates."""
    # UTC-12 and UTC+14 can place the same instant two calendar days apart.
    margin = timedelta(days=2)
    search_start = start_date - margin
    search_end_exclusive = end_date + timedelta(days=1) + margin
    return (
        'worklogAuthor = currentUser() '
        f'AND worklogDate >= "{search_start:%Y/%m/%d}" '
        f'AND worklogDate < "{search_end_exclusive:%Y/%m/%d}"'
    )


def fetch_all_worklogs_for_issue(issue_id_or_key: str) -> list:
    """Fetch all pages of worklogs for an issue."""
    worklogs = []
    start_at = 0
    max_results = 100

    while True:
        url = f"{JIRA_DOMAIN}/rest/api/3/issue/{issue_id_or_key}/worklog"
        params = {"startAt": start_at, "maxResults": max_results}
        resp = requests.get(url, auth=auth, headers=headers, params=params, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        items = data.get("worklogs", [])
        worklogs.extend(items)

        if start_at + len(items) >= data.get("total", 0):
            break
        start_at += len(items)

    return worklogs


def format_duration(seconds: int) -> str:
    """Format the absolute duration in seconds as 'X h YY m'."""
    abs_sec = abs(seconds)
    hours = abs_sec // 3600
    mins = (abs_sec % 3600) // 60
    return f"{hours} h {mins:02d} m"


# =====================================================================
# 3. BALANCE CALCULATION AND SUMMARY
# =====================================================================
def get_balance_summary():
    my_account_id = get_current_user_account_id()
    start_date, end_date = get_target_period()
    jql = build_worklog_jql(start_date, end_date)

    working_days = count_working_days(start_date, end_date)
    norm_seconds = working_days * DAILY_WORKING_SECONDS

    # Enhanced JQL search uses a continuation token instead of an offset.
    issues = []
    search_url = f"{JIRA_DOMAIN}/rest/api/3/search/jql"
    payload = {"jql": jql, "fields": ["worklog"], "maxResults": 50}

    while True:
        resp = requests.post(search_url, auth=auth, headers=headers, json=payload, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        issues.extend(data["issues"])

        next_token = data.get("nextPageToken")
        if data.get("isLast") or not next_token:
            break
        payload = {**payload, "nextPageToken": next_token}

    # Sum the time logged across all matching issues.
    worked_seconds = 0

    for issue in issues:
        key = issue["key"]
        wl_field = issue["fields"].get("worklog", {})
        total_wl_count = wl_field.get("total", 0)

        if total_wl_count > len(wl_field.get("worklogs", [])):
            worklogs = fetch_all_worklogs_for_issue(key)
        else:
            worklogs = wl_field.get("worklogs", [])

        for wl in worklogs:
            # Only count the current user's worklogs.
            if wl.get("author", {}).get("accountId") != my_account_id:
                continue

            # Remove the JQL margin using the worklog's date in the reporting time zone.
            started = datetime.fromisoformat(wl["started"])
            if start_date <= started.astimezone(TIMEZONE).date() <= end_date:
                worked_seconds += wl.get("timeSpentSeconds", 0)

    # Calculate the difference between logged and expected time.
    diff_seconds = worked_seconds - norm_seconds
    if diff_seconds > 0:
        balance = f"+{format_duration(diff_seconds)} (overtime)"
    elif diff_seconds < 0:
        balance = f"-{format_duration(diff_seconds)} (shortfall)"
    else:
        balance = format_duration(diff_seconds)

    # Display only the overall balance summary.
    print("=" * 60)
    print("MONTHLY WORKING TIME BALANCE (THROUGH YESTERDAY)")
    print(f"Reporting period:       {start_date.isoformat()} – {end_date.isoformat()}")
    print(f"Total logged time:      {format_duration(worked_seconds)}")
    day_label = "day" if working_days == 1 else "days"
    daily_duration = format_duration(DAILY_WORKING_SECONDS).removesuffix(" 00 m")
    print(f"Expected working time:  {working_days} {day_label} × {daily_duration} = {format_duration(norm_seconds)}")
    print(f"Balance:                {balance}")
    print("=" * 60)


if __name__ == "__main__":
    try:
        get_balance_summary()
    except requests.exceptions.Timeout:
        raise SystemExit("Jira request timed out. Check your connection and try again.") from None
    except requests.exceptions.ConnectionError:
        raise SystemExit("Jira connection failed. Check JIRA_DOMAIN and your network.") from None
