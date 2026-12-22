#!/usr/bin/env python3

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import IntEnum
import json
import os
import re
import sys
from typing import NoReturn
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import holidays
import requests
from requests.auth import HTTPBasicAuth


class ExitCode(IntEnum):
    """Process statuses shared with run.sh and its callers."""

    SUCCESS = 0
    UNEXPECTED = 1
    CONFIG = 2
    AUTHENTICATION = 3
    PERMISSION = 4
    CONNECTION = 5
    JIRA_API = 6
    RATE_LIMIT = 7


def fail(code: ExitCode, message: str) -> NoReturn:
    """Keep diagnostics off stdout so callers can parse successful reports."""
    print(message, file=sys.stderr)
    raise SystemExit(code)


# --- Jira connection settings ---
for name in ("JIRA_DOMAIN", "JIRA_EMAIL", "JIRA_API_TOKEN"):
    if not os.environ.get(name, "").strip():
        fail(ExitCode.CONFIG, f"Missing or empty required environment variable: {name}")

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
    fail(ExitCode.CONFIG, f"Invalid or unavailable time zone: {TIMEZONE_NAME!r}")


# =====================================================================
# 1. WORKING CALENDAR
# =====================================================================
COUNTRY = os.environ.get("COUNTRY", "CZ").strip().upper()
SUBDIVISION = os.environ.get("SUBDIVISION", "").strip() or None

subdivisions = holidays.list_supported_countries().get(COUNTRY)
if subdivisions is None:
    fail(ExitCode.CONFIG, f"Unsupported COUNTRY: {COUNTRY!r}")

if SUBDIVISION:
    # Preserve the library's spelling for named regions and uppercase unlisted aliases.
    region_names = {name.casefold(): name for name in subdivisions}
    SUBDIVISION = region_names.get(SUBDIVISION.casefold(), SUBDIVISION.upper())

try:
    calendar = holidays.country_holidays(COUNTRY, subdiv=SUBDIVISION)
except NotImplementedError:
    fail(ExitCode.CONFIG, f"Unsupported SUBDIVISION for {COUNTRY}: {SUBDIVISION!r}")


def parse_daily_working_hours(value: str) -> int:
    """Convert decimal hours to seconds, requiring an exact number of minutes."""
    hours = value.strip().replace(",", ".")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", hours):
        numerator, denominator = Decimal(hours).as_integer_ratio()
        minutes, remainder = divmod(numerator * 60, denominator)
        if not remainder and 0 < minutes <= 24 * 60:
            return minutes * 60
    fail(
        ExitCode.CONFIG,
        "Invalid DAILY_WORKING_HOURS: use more than 0 and at most 24 hours "
        "in whole minutes (e.g. 8, 7.5 or 7,5)."
    )


DAILY_WORKING_SECONDS = parse_daily_working_hours(os.environ.get("DAILY_WORKING_HOURS", "8"))
OUTPUT_FORMAT = os.environ.get("OUTPUT_FORMAT", "text").strip().lower()
if OUTPUT_FORMAT not in ("text", "json"):
    fail(ExitCode.CONFIG, "Invalid OUTPUT_FORMAT: use text or json.")


def count_working_days(start_date: date, end_date: date) -> int:
    """Count working days in the configured calendar, including both endpoints."""
    if start_date > end_date:
        return 0
    return calendar.get_working_days_count(start_date, end_date)


# =====================================================================
# 2. REPORTING PERIOD AND JIRA REST API
# =====================================================================
@dataclass(frozen=True)
class JiraUser:
    """The authenticated user whose worklogs are included in the report."""

    account_id: str
    display_name: str | None


def jira_json(response: requests.Response) -> dict:
    """Classify HTTP failures before decoding a potentially non-JSON error body."""
    status = response.status_code
    if status == 401:
        fail(ExitCode.AUTHENTICATION, "Jira authentication failed (HTTP 401). Check your email and API token.")
    if status == 403:
        fail(ExitCode.PERMISSION, "Jira denied access (HTTP 403). Check your permissions.")
    if status == 429:
        fail(ExitCode.RATE_LIMIT, "Jira rate limit exceeded (HTTP 429). Try again later.")
    if not 200 <= status < 300:
        fail(ExitCode.JIRA_API, f"Jira API request failed (HTTP {status}).")
    data = response.json()
    if not isinstance(data, dict):
        fail(ExitCode.JIRA_API, "Expected a JSON object from Jira.")
    return data


def get_current_user() -> JiraUser:
    """Fetch the authenticated user's account ID and optional display name."""
    resp = requests.get(
        f"{JIRA_DOMAIN}/rest/api/3/myself", auth=auth, headers=headers, timeout=HTTP_TIMEOUT
    )
    data = jira_json(resp)
    return JiraUser(account_id=data["accountId"], display_name=data.get("displayName"))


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
        data = jira_json(resp)

        items = data.get("worklogs", [])
        worklogs.extend(items)

        start_at += len(items)
        if start_at >= data.get("total", 0):
            break
        if not items:
            fail(
                ExitCode.JIRA_API,
                f"Jira returned an empty worklog page for {issue_id_or_key} at startAt={start_at} "
                "before reaching the reported total."
            )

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
@dataclass(frozen=True)
class BalanceReport:
    """Monthly totals shared by the text and JSON renderers."""

    user: JiraUser
    start_date: date
    end_date: date
    working_days: int
    logged_seconds: int
    daily_working_seconds: int
    timezone: str
    country: str
    subdivision: str | None
    id: UUID = field(default_factory=uuid4)
    generated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def expected_seconds(self) -> int:
        return self.working_days * self.daily_working_seconds

    @property
    def balance_seconds(self) -> int:
        return self.logged_seconds - self.expected_seconds


def get_balance_summary() -> BalanceReport:
    """Calculate the current user's balance for the reporting period."""
    user = get_current_user()
    start_date, end_date = get_target_period()
    jql = build_worklog_jql(start_date, end_date)

    working_days = count_working_days(start_date, end_date)

    # Enhanced JQL search uses a continuation token instead of an offset.
    issues = []
    search_url = f"{JIRA_DOMAIN}/rest/api/3/search/jql"
    payload = {"jql": jql, "fields": ["worklog"], "maxResults": 50}

    while True:
        resp = requests.post(search_url, auth=auth, headers=headers, json=payload, timeout=HTTP_TIMEOUT)
        data = jira_json(resp)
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
            if wl.get("author", {}).get("accountId") != user.account_id:
                continue

            # Remove the JQL margin using the worklog's date in the reporting time zone.
            started = datetime.fromisoformat(wl["started"])
            if start_date <= started.astimezone(TIMEZONE).date() <= end_date:
                worked_seconds += wl.get("timeSpentSeconds", 0)

    return BalanceReport(
        user=user,
        start_date=start_date,
        end_date=end_date,
        working_days=working_days,
        logged_seconds=worked_seconds,
        daily_working_seconds=DAILY_WORKING_SECONDS,
        timezone=TIMEZONE_NAME,
        country=COUNTRY,
        subdivision=SUBDIVISION,
    )


def format_json(report: BalanceReport) -> str:
    """Serialize schema version 1 without rounding durations to minutes."""
    return json.dumps({
        "schemaVersion": 1,
        "id": str(report.id),
        "source": "urn:jira-worklog-balance",
        "generatedAt": report.generated_at.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "user": {
            "accountId": report.user.account_id,
            "displayName": report.user.display_name,
        },
        "period": {
            "start": report.start_date.isoformat(),
            "end": report.end_date.isoformat(),
            "days": (report.end_date - report.start_date).days + 1,
            "isFullMonth": (
                report.start_date == report.end_date.replace(day=1)
                and (report.end_date + timedelta(days=1)).day == 1
            ),
        },
        "calendar": {
            "timezone": report.timezone,
            "country": report.country,
            "subdivision": report.subdivision,
            "dailyWorkingSeconds": report.daily_working_seconds,
        },
        "summary": {
            "workingDays": report.working_days,
            "expectedSeconds": report.expected_seconds,
            "loggedSeconds": report.logged_seconds,
            "balanceSeconds": report.balance_seconds,
        },
    })


def format_text(report: BalanceReport, *, color: bool = False) -> str:
    """Render the dashboard, optionally highlighting the title, progress and balance with ANSI colors."""
    def style(text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    diff_seconds = report.balance_seconds
    if diff_seconds > 0:
        balance = f"▲  +{format_duration(diff_seconds)}  Overtime"
        accent = "32"
    elif diff_seconds < 0:
        balance = f"▼  -{format_duration(diff_seconds)}  Shortfall"
        accent = "31"
    else:
        balance = f"✓  {format_duration(diff_seconds)}  On target"
        accent = "34"

    if report.expected_seconds:
        # Cap only the bar so overtime still shows the actual percentage.
        width = 40
        filled = min(width, width * report.logged_seconds // report.expected_seconds)
        bar = style("█" * filled, accent) + style("░" * (width - filled), "2")
        progress = f"{bar}  {100 * report.logged_seconds / report.expected_seconds:.1f} %"
    else:
        progress = "No working days in this period"

    region = f"{report.country}-{report.subdivision}" if report.subdivision else report.country
    daily_duration = format_duration(report.daily_working_seconds).removesuffix(" 00 m")
    rule = style("─" * 54, "2")
    return "\n".join([
        "  " + style("⏱  Jira Worklog Balance", "1;36"),
        f"  {report.start_date:%B %Y} · Through yesterday",
        f"  {rule}",
        f"  Period        {report.start_date} – {report.end_date}",
        f"  Working days  {report.working_days} × {daily_duration}",
        "",
        "  Expected      " + style(format_duration(report.expected_seconds), "1"),
        "  Logged        " + style(format_duration(report.logged_seconds), "1"),
        "",
        f"  {progress}",
        "",
        "  " + style(balance, f"1;{accent}"),
        f"  {rule}",
    ])


def main() -> ExitCode:
    """Run one report and translate Jira client failures into CLI statuses."""
    if JIRA_DOMAIN.lstrip().lower().startswith("http://"):
        print(
            "WARNING: Using HTTP instead of HTTPS. Your email and API token will be transmitted unencrypted.",
            file=sys.stderr,
        )
    try:
        report = get_balance_summary()
    except (requests.exceptions.InvalidURL, requests.exceptions.MissingSchema, requests.exceptions.InvalidSchema):
        fail(ExitCode.CONFIG, "Invalid JIRA_DOMAIN. Provide a full Jira URL.")
    except requests.exceptions.Timeout:
        fail(ExitCode.CONNECTION, "Jira request timed out. Check your connection and try again.")
    except requests.exceptions.ConnectionError:
        fail(ExitCode.CONNECTION, "Jira connection failed. Check JIRA_DOMAIN and your network.")
    except requests.exceptions.RequestException:
        fail(ExitCode.JIRA_API, "Jira API request failed or returned invalid JSON.")
    except (KeyError, ValueError, TypeError, AttributeError):
        fail(ExitCode.JIRA_API, "Jira returned invalid or incomplete report data.")

    if OUTPUT_FORMAT == "json":
        print(format_json(report))
    else:
        terminal = sys.stdout.isatty() or os.getenv("JIRA_REPORT_TTY") == "1"
        print(format_text(report, color=terminal and not os.getenv("NO_COLOR")))
    return ExitCode.SUCCESS


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        fail(ExitCode.UNEXPECTED, f"Unexpected error ({type(error).__name__}).")
