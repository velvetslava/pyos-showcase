"""
PYOS Morning Briefing Agent
Pulls data from multiple sources (health wearable, calendar, email)
and generates a unified morning data snapshot.

This is the data ingestion layer -- the AI diagnosis layer runs on top
of this output using the prioritization prompt (see prompts/prioritization.md).

Architecture:
  Health API  ----+
  Calendar API ---+--> normalize --> render_markdown --> morning_data.md
  Email API ------+
"""

import os
import json
import re
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Optional

import httpx

# ── Configuration ──────────────────────────────────────

OUTPUT_DIR = os.environ.get("PYOS_OUTPUT_DIR", "./outputs")
CREDENTIALS_DIR = os.environ.get("PYOS_CREDENTIALS_DIR", "./.credentials")


@dataclass
class HealthMetrics:
    """Normalized health data from wearable API."""
    recovery_score: Optional[float] = None
    resting_hr: Optional[float] = None
    hrv_ms: Optional[float] = None
    sleep_score: Optional[float] = None
    sleep_hours: Optional[float] = None
    strain: Optional[float] = None
    avg_hr: Optional[float] = None
    recovery_date: str = ""
    sleep_date: str = ""
    status: str = "unknown"


@dataclass
class CalendarEvent:
    """Single calendar event."""
    summary: str = ""
    start: str = ""
    end: str = ""
    date: str = ""


@dataclass
class EmailItem:
    """Single email summary."""
    sender: str = ""
    subject: str = ""
    date: str = ""


@dataclass
class AccountData:
    """Data from one account (calendar + email)."""
    account_label: str = ""
    events: list = field(default_factory=list)
    emails: list = field(default_factory=list)


# ── Health Wearable Integration ────────────────────────

class HealthWearableClient:
    """
    Generic health wearable API client.
    Handles OAuth2 token refresh and data normalization.

    Supports multiple wearable APIs by abstracting the endpoint
    structure. Concrete implementations override endpoint URLs
    and response parsing.
    """

    BASE_URL = "https://api.example.com/v1"

    def __init__(self, credentials_dir: str = CREDENTIALS_DIR):
        self.credentials_dir = credentials_dir
        self.token_path = os.path.join(credentials_dir, "health_token.json")

    def get_access_token(self) -> Optional[str]:
        """
        Load access token with auto-refresh.

        Token lifecycle:
        1. Load stored token from disk
        2. If expired, use refresh_token to obtain new access_token
        3. If refresh fails, return None (manual re-auth needed)
        4. Save updated token to disk
        """
        if not os.path.exists(self.token_path):
            return None

        with open(self.token_path) as f:
            token_data = json.load(f)

        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        expires_at = token_data.get("expires_at", 0)

        if datetime.now().timestamp() < expires_at:
            return access_token

        # Token expired -- attempt refresh
        if not refresh_token:
            return None

        return self._refresh_token(refresh_token, token_data)

    def _refresh_token(self, refresh_token: str, token_data: dict) -> Optional[str]:
        """
        Refresh OAuth2 token.

        Key implementation detail: some APIs require client_secret_post
        (credentials in POST body) rather than client_secret_basic
        (credentials in Authorization header). This matters for
        compatibility with different OAuth2 implementations.
        """
        try:
            with httpx.Client() as client:
                response = client.post(
                    f"{self.BASE_URL}/oauth/token",
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": refresh_token,
                        "client_id": token_data.get("client_id", ""),
                        "client_secret": token_data.get("client_secret", ""),
                    },
                )
                if response.status_code == 200:
                    new_data = response.json()
                    token_data["access_token"] = new_data["access_token"]
                    token_data["expires_at"] = (
                        datetime.now().timestamp() + new_data.get("expires_in", 3600)
                    )
                    if "refresh_token" in new_data:
                        token_data["refresh_token"] = new_data["refresh_token"]

                    with open(self.token_path, "w") as f:
                        json.dump(token_data, f)

                    return new_data["access_token"]
        except Exception as e:
            print(f"  token refresh failed: {e}")

        return None

    def pull(self) -> HealthMetrics:
        """Pull latest health metrics from the wearable API."""
        token = self.get_access_token()
        if not token:
            return HealthMetrics(status="not connected -- run auth flow")

        headers = {"Authorization": f"Bearer {token}"}
        metrics = HealthMetrics(status="connected")

        with httpx.Client() as client:
            # Recovery endpoint
            metrics = self._pull_recovery(client, headers, metrics)
            # Sleep endpoint
            metrics = self._pull_sleep(client, headers, metrics)
            # Strain/activity endpoint
            metrics = self._pull_strain(client, headers, metrics)

        return metrics

    def _pull_recovery(
        self, client: httpx.Client, headers: dict, metrics: HealthMetrics
    ) -> HealthMetrics:
        """Pull recovery data (recovery score, resting HR, HRV)."""
        try:
            r = client.get(f"{self.BASE_URL}/recovery?limit=1", headers=headers)
            if r.status_code == 200:
                records = r.json().get("records", [])
                if records and records[0].get("score"):
                    score = records[0]["score"]
                    metrics.recovery_score = score.get("recovery_score")
                    metrics.resting_hr = score.get("resting_heart_rate")
                    # Some APIs return HRV in milliseconds, some in ms*1000
                    hrv_raw = score.get("hrv_rmssd_milli", 0)
                    metrics.hrv_ms = round(hrv_raw / 1000, 1) if hrv_raw > 100 else hrv_raw
                    metrics.recovery_date = records[0].get("created_at", "")[:10]
        except Exception:
            pass
        return metrics

    def _pull_sleep(
        self, client: httpx.Client, headers: dict, metrics: HealthMetrics
    ) -> HealthMetrics:
        """Pull sleep data (sleep score, duration)."""
        try:
            r = client.get(f"{self.BASE_URL}/sleep?limit=3", headers=headers)
            if r.status_code == 200:
                records = r.json().get("records", [])
                if records and records[0].get("score"):
                    score = records[0]["score"]
                    metrics.sleep_score = score.get("sleep_performance_percentage")
                    # Duration is nested in stage_summary, not in root score
                    stages = score.get("stage_summary", {})
                    total_ms = stages.get("total_in_bed_time_milli", 0)
                    metrics.sleep_hours = round(total_ms / 3_600_000, 1)
                    metrics.sleep_date = records[0].get("created_at", "")[:10]
        except Exception:
            pass
        return metrics

    def _pull_strain(
        self, client: httpx.Client, headers: dict, metrics: HealthMetrics
    ) -> HealthMetrics:
        """Pull strain/activity data."""
        try:
            r = client.get(f"{self.BASE_URL}/cycle?limit=1", headers=headers)
            if r.status_code == 200:
                records = r.json().get("records", [])
                if records and records[0].get("score"):
                    score = records[0]["score"]
                    metrics.strain = score.get("strain")
                    metrics.avg_hr = score.get("average_heart_rate")
        except Exception:
            pass
        return metrics


# ── Calendar Integration ──────────────────────────────

class CalendarClient:
    """
    Google Calendar API client.
    Pulls events for a 7-day window from the primary calendar.
    Supports multiple accounts via separate credential files.
    """

    def __init__(self, account_id: str = "1"):
        self.account_id = account_id

    def get_credentials(self):
        """
        Load OAuth2 credentials for this account.
        Uses google-auth library for token management.

        Returns None if not authenticated (user needs to run auth flow).
        """
        # In production, this loads from:
        #   credentials/google_token_{account_id}.json
        # and uses google.oauth2.credentials.Credentials
        raise NotImplementedError("Implement with google-auth library")

    def pull(self) -> AccountData:
        """Pull calendar events + email summary for one account."""
        creds = self.get_credentials()
        if not creds:
            return AccountData(
                account_label=f"account-{self.account_id}",
                events=[],
                emails=[{"sender": "error", "subject": "not authenticated"}],
            )

        account = AccountData(account_label=f"account-{self.account_id}")

        # Calendar: 7-day window
        account.events = self._pull_events(creds)

        # Email: unread non-promotional
        account.emails = self._pull_emails(creds)

        return account

    def _pull_events(self, creds) -> list[CalendarEvent]:
        """
        Pull calendar events for the next 7 days.

        Uses Google Calendar API v3:
        - calendarId: "primary"
        - singleEvents: True (expand recurring)
        - orderBy: startTime
        """
        # In production:
        # service = build("calendar", "v3", credentials=creds)
        # events = service.events().list(...).execute()

        now = datetime.utcnow()
        time_min = now.strftime("%Y-%m-%dT00:00:00Z")
        time_max = (now + timedelta(days=7)).strftime("%Y-%m-%dT23:59:59Z")

        # Placeholder -- real implementation uses googleapiclient
        events = []
        # for ev in api_response.get("items", []):
        #     start = ev["start"].get("dateTime", ev["start"].get("date", ""))
        #     events.append(CalendarEvent(
        #         summary=ev.get("summary", "(no title)"),
        #         start=start,
        #         end=ev["end"].get("dateTime", ""),
        #         date=start[:10],
        #     ))
        return events

    def _pull_emails(self, creds) -> list[EmailItem]:
        """
        Pull unread emails, excluding promotions/social/updates.

        Query: is:unread -category:promotions -category:social -category:updates
        Max: 15 emails per account
        """
        emails = []
        # In production:
        # service = build("gmail", "v1", credentials=creds)
        # results = service.users().messages().list(
        #     userId="me",
        #     q="is:unread -category:promotions -category:social -category:updates",
        #     maxResults=15,
        # ).execute()
        #
        # For each message, fetch metadata headers (Subject, From, Date)
        # Clean the From field: remove angle-bracket email, keep display name
        # from_clean = re.sub(r"<[^>]+>", "", from_raw).strip().strip('"')
        return emails


# ── Markdown Renderer ──────────────────────────────────

class MorningDataRenderer:
    """
    Renders all pulled data into a single markdown file.

    Output structure:
    - Health section (recovery, sleep, strain)
    - Calendar section (events grouped by day, TODAY highlighted)
    - Email section (unread by account)
    - Timestamp

    This markdown file is then consumed by the AI diagnosis layer
    (the morning briefing prompt) for cross-domain analysis.
    """

    def render(
        self,
        accounts: list[AccountData],
        health: HealthMetrics,
    ) -> str:
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        lines = [f"# morning data -- {today}", ""]

        # Health section
        lines.extend(self._render_health(health))

        # Calendar section (grouped by day)
        lines.extend(self._render_calendar(accounts, today))

        # Email section
        lines.extend(self._render_email(accounts))

        lines.append(f"*pulled: {now.strftime('%Y-%m-%d %H:%M')}*")
        return "\n".join(lines)

    def _render_health(self, health: HealthMetrics) -> list[str]:
        lines = ["## health", ""]
        if health.recovery_score is not None:
            lines.append(f"- recovery: {health.recovery_score}% ({health.recovery_date})")
            lines.append(f"- resting HR: {health.resting_hr or '?'} bpm")
            lines.append(f"- HRV: {health.hrv_ms or '?'} ms")
        else:
            lines.append("- no recent recovery data")

        if health.sleep_score is not None:
            lines.append(f"- sleep: {health.sleep_score}% | {health.sleep_hours or '?'}h")

        if health.strain is not None and health.strain > 0:
            lines.append(f"- strain: {health.strain} | avg HR: {health.avg_hr or '?'}")

        lines.append("")
        return lines

    def _render_calendar(self, accounts: list[AccountData], today: str) -> list[str]:
        lines = ["## calendar", ""]
        for acc in accounts:
            lines.append(f"### {acc.account_label}")
            lines.append("")
            if not acc.events:
                lines.append("- no events this week")
            else:
                current_date = ""
                for ev in acc.events:
                    d = ev.date
                    if d != current_date:
                        current_date = d
                        day_label = "TODAY" if d == today else d
                        lines.append(f"**{day_label}:**")
                    start_time = ev.start[11:16] if len(ev.start) > 11 else "all-day"
                    end_time = ev.end[11:16] if len(ev.end) > 11 else ""
                    time_str = f"{start_time}-{end_time}" if end_time else start_time
                    lines.append(f"- {time_str} {ev.summary}")
            lines.append("")
        return lines

    def _render_email(self, accounts: list[AccountData]) -> list[str]:
        lines = ["## email (unread, non-promo)", ""]
        for acc in accounts:
            if not acc.emails:
                continue
            lines.append(f"### {acc.account_label} ({len(acc.emails)} unread)")
            lines.append("")
            for email in acc.emails:
                lines.append(f"- **{email.sender}** -- {email.subject}")
            lines.append("")
        return lines


# ── Main Pipeline ──────────────────────────────────────

def run_morning_pull(
    account_ids: list[str] = None,
    output_path: str = None,
) -> str:
    """
    Execute the full morning data pull pipeline.

    1. Pull health metrics from wearable API
    2. Pull calendar + email from each account
    3. Render to markdown
    4. Save to output file
    5. Return the markdown content

    Error handling philosophy:
    - If a source fails, log and continue with others
    - A briefing with 3/5 sources is better than no briefing
    - Never block on a single API failure
    """
    if account_ids is None:
        account_ids = ["1"]

    if output_path is None:
        output_path = os.path.join(OUTPUT_DIR, "morning_data.md")

    # Pull health data
    print("pulling health data...")
    health_client = HealthWearableClient()
    health = health_client.pull()
    print(f"  status: {health.status} | recovery: {health.recovery_score or 'n/a'}")

    # Pull calendar + email for each account
    accounts = []
    for aid in account_ids:
        print(f"pulling account {aid}...")
        try:
            cal_client = CalendarClient(aid)
            account = cal_client.pull()
            print(f"  {account.account_label}: {len(account.events)} events, {len(account.emails)} unread")
            accounts.append(account)
        except Exception as e:
            print(f"  account {aid} failed: {e}")
            accounts.append(AccountData(account_label=f"account-{aid} (error)"))

    # Render
    renderer = MorningDataRenderer()
    markdown = renderer.render(accounts, health)

    # Save
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        f.write(markdown)

    print(f"\nsaved: {output_path}")
    total_events = sum(len(a.events) for a in accounts)
    total_emails = sum(len(a.emails) for a in accounts)
    print(f"events: {total_events} | mail: {total_emails} | health: {health.status}")

    return markdown


if __name__ == "__main__":
    run_morning_pull()
