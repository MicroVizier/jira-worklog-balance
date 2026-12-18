#!/usr/bin/env python3

from datetime import date, datetime, time, timedelta
import os
from zoneinfo import ZoneInfo
import requests
from requests.auth import HTTPBasicAuth

# --- Konfigurace připojení k Jira ---
JIRA_DOMAIN = os.environ["JIRA_DOMAIN"].rstrip("/")
JIRA_EMAIL = os.environ["JIRA_EMAIL"]
JIRA_API_TOKEN = os.environ["JIRA_API_TOKEN"]

auth = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
headers = {"Accept": "application/json", "Content-Type": "application/json"}
TZ_PRAGUE = ZoneInfo("Europe/Prague")


# =====================================================================
# 1. ČESKÉ STÁTNÍ A OSTATNÍ SVÁTKY (zákon č. 245/2000 Sb.)
# =====================================================================
def get_easter_sunday(year: int) -> date:
    """Výpočet data Velikonoční neděle (Meeus/Jones/Butcher algoritmus)."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def get_czech_holidays(year: int) -> set[date]:
    """Vrátí množinu všech českých svátků pro daný rok dle zákona č. 245/2000 Sb."""
    holidays = {
        date(year, 1, 1),  # Den obnovy sam. čes. státu a Nový rok
        date(year, 5, 1),  # Svátek práce
        date(year, 5, 8),  # Den vítězství
        date(year, 7, 5),  # Den slovanských věrozvěstů Cyrila a Metoděje
        date(year, 7, 6),  # Den upálení mistra Jana Husa
        date(year, 9, 28),  # Den české státnosti
        date(year, 10, 28),  # Den vzniku samostatného československého státu
        date(
            year, 11, 17
        ),  # Den boje za svobodu a demokracii a Mezinárodní den studentstva
        date(year, 12, 24),  # Štědrý den
        date(year, 12, 25),  # 1. svátek vánoční
        date(year, 12, 26),  # 2. svátek vánoční
    }
    easter_sunday = get_easter_sunday(year)
    holidays.add(easter_sunday - timedelta(days=2))  # Velký pátek
    holidays.add(easter_sunday + timedelta(days=1))  # Velikonoční pondělí
    return holidays


def count_working_days(start_date: date, end_date: date) -> int:
    """
    Spočítá počet dnů N v období [start_date, end_date], které:
    a) jsou pondělí až pátek,
    b) a zároveň NEJSOU českým svátkem dle zákona č. 245/2000 Sb.
    """
    working_days = 0
    curr = start_date
    holidays_cache = {}

    while curr <= end_date:
        if curr.year not in holidays_cache:
            holidays_cache[curr.year] = get_czech_holidays(curr.year)

        if curr.weekday() < 5 and curr not in holidays_cache[curr.year]:
            working_days += 1

        curr += timedelta(days=1)

    return working_days


# =====================================================================
# 2. ČASOVÉ OBDOBÍ A REST API JIRA
# =====================================================================
def get_current_user_account_id() -> str:
    """Načte accountId přihlášeného uživatele."""
    resp = requests.get(f"{JIRA_DOMAIN}/rest/api/3/myself", auth=auth, headers=headers)
    resp.raise_for_status()
    return resp.json()["accountId"]


def get_target_period():
    """Určí přesné sledované období (včetně výjimky pro 1. den v měsíci)."""
    now = datetime.now(TZ_PRAGUE)
    today = now.date()

    if today.day == 1:
        # 1. den v měsíci -> celý předchozí kalendářní měsíc
        first_of_this_month = today.replace(day=1)
        last_of_prev_month = first_of_this_month - timedelta(days=1)
        first_of_prev_month = last_of_prev_month.replace(day=1)

        start_dt = datetime.combine(first_of_prev_month, time.min, tzinfo=TZ_PRAGUE)
        end_dt = datetime.combine(last_of_prev_month, time.max, tzinfo=TZ_PRAGUE)
        jql = (
            "worklogAuthor = currentUser() AND worklogDate >= startOfMonth('-1M') "
            "AND worklogDate <= endOfMonth('-1M')"
        )
    else:
        # Běžný den -> od 1. dne aktuálního měsíce do včerejška 23:59:59
        start_of_month = today.replace(day=1)
        yesterday = today - timedelta(days=1)

        start_dt = datetime.combine(start_of_month, time.min, tzinfo=TZ_PRAGUE)
        end_dt = datetime.combine(yesterday, time.max, tzinfo=TZ_PRAGUE)
        jql = (
            "worklogAuthor = currentUser() AND worklogDate >= startOfMonth() "
            "AND worklogDate < startOfDay()"
        )

    return start_dt, end_dt, jql


def fetch_all_worklogs_for_issue(issue_id_or_key: str) -> list:
    """Dopaginuje worklogy pro úkoly s více než 20 záznamy."""
    worklogs = []
    start_at = 0
    max_results = 100

    while True:
        url = f"{JIRA_DOMAIN}/rest/api/3/issue/{issue_id_or_key}/worklog"
        params = {"startAt": start_at, "maxResults": max_results}
        resp = requests.get(url, auth=auth, headers=headers, params=params)
        resp.raise_for_status()
        data = resp.json()

        items = data.get("worklogs", [])
        worklogs.extend(items)

        if start_at + len(items) >= data.get("total", 0):
            break
        start_at += len(items)

    return worklogs


def format_duration(seconds: int) -> str:
    """Formátuje sekundy na řetězec 'X h YY m'."""
    abs_sec = abs(seconds)
    hours = abs_sec // 3600
    mins = (abs_sec % 3600) // 60
    return f"{hours} h {mins:02d} m"


# =====================================================================
# 3. HLAVNÍ VÝPOČET A SOUHRN
# =====================================================================
def get_balance_summary():
    my_account_id = get_current_user_account_id()
    start_dt, end_dt, jql = get_target_period()

    start_date = start_dt.date()
    end_date = end_dt.date()

    # Norma fondu pracovní doby
    N = count_working_days(start_date, end_date)
    norm_seconds = N * 28800  # N × 8 h × 3600 s

    # Enhanced JQL search uses a continuation token instead of an offset.
    issues = []
    search_url = f"{JIRA_DOMAIN}/rest/api/3/search/jql"
    payload = {"jql": jql, "fields": ["worklog"], "maxResults": 50}

    while True:
        resp = requests.post(search_url, auth=auth, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        issues.extend(data["issues"])

        next_token = data.get("nextPageToken")
        if data.get("isLast") or not next_token:
            break
        payload = {**payload, "nextPageToken": next_token}

    # Procházení worklogů a sčítání času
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
            # Kontrola autora
            if wl.get("author", {}).get("accountId") != my_account_id:
                continue

            # Kontrola data started (včetně víkendů a svátků)
            started_raw = wl.get("started")
            # Python 3.9 expects +01:00 instead of Jira's +0100.
            if started_raw[-5:-4] in ("+", "-") and started_raw[-4:].isdigit():
                started_raw = started_raw[:-2] + ":" + started_raw[-2:]
            started_dt = datetime.fromisoformat(started_raw)

            if start_dt <= started_dt <= end_dt:
                worked_seconds += wl.get("timeSpentSeconds", 0)

    # Výpočet odchylky
    diff_seconds = worked_seconds - norm_seconds
    if diff_seconds >= 0:
        odchylka_str = f"+{format_duration(diff_seconds)} (přesčas)"
    else:
        odchylka_str = f"-{format_duration(diff_seconds)} (manko)"

    # Prezentace pouze souhrnné bilance
    print("=" * 60)
    print("MĚSÍČNÍ BILANCE ODPRACOVANÉHO ČASU (KE VČEREJŠÍMU DNI)")
    print(f"Sledované období:        {start_date.strftime('%d.%m.%Y')} – {end_date.strftime('%d.%m.%Y')}")
    print(f"Celkový odpracovaný čas: {format_duration(worked_seconds)}")
    print(f"Fond pracovní doby:      {N} dní × 8 h = {format_duration(norm_seconds)}")
    print(f"Výsledná odchylka:       {odchylka_str}")
    print("=" * 60)


if __name__ == "__main__":
    get_balance_summary()
