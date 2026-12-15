import datetime
import logging
from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from decouple import config
from django.utils import timezone

logger = logging.getLogger(__name__)


SCOPES = [
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/meetings.space.created',
]


def get_google_credentials():
    client_id = config('GOOGLE_CLIENT_ID', default=None)
    client_secret = config('GOOGLE_CLIENT_SECRET', default=None)
    refresh_token = config('GOOGLE_REFRESH_TOKEN', default=None)

    if not all([client_id, client_secret, refresh_token]):
        return None

    try:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=SCOPES
        )

        if not creds.valid:
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                return None

        return creds
    except Exception:
        logger.exception("Could not initialize Google API credentials")
        return None


def get_calendar_service():
    """Build a Google Calendar service using the configured OAuth refresh token."""
    credentials = get_google_credentials()
    if not credentials:
        return None
    try:
        return build('calendar', 'v3', credentials=credentials)
    except Exception:
        logger.exception("Could not initialize the Google Calendar service")
        return None


def get_meet_service():
    """Build a Google Meet service using the configured OAuth refresh token."""
    credentials = get_google_credentials()
    if not credentials:
        return None
    try:
        return build('meet', 'v2', credentials=credentials)
    except Exception:
        logger.exception("Could not initialize the Google Meet service")
        return None


def create_meet_event(
    start_time,
    summary="EyeSphere online consultation",
    duration_minutes=30,
    attendees=None,
):
    """
    Create a Google Calendar event with a Meet link and return the link.
    Naive datetimes are interpreted in Django's configured timezone.
    """
    if isinstance(start_time, str):
        try:
            start_dt = datetime.datetime.fromisoformat(start_time)
        except ValueError:
            return None, "Enter a valid date and time."
    else:
        start_dt = start_time

    if not isinstance(start_dt, datetime.datetime):
        return None, "Enter a valid date and time."
    event_timezone = ZoneInfo(config('TIME_ZONE', default='UTC'))
    if timezone.is_naive(start_dt):
        start_dt = timezone.make_aware(
            start_dt,
            event_timezone,
        )
    else:
        start_dt = start_dt.astimezone(event_timezone)

    end_dt = start_dt + datetime.timedelta(minutes=duration_minutes)
    invited_emails = list(dict.fromkeys(
        email.strip() for email in (attendees or []) if email and email.strip()
    ))
    if not invited_emails:
        return None, "At least one participant email address is required."

    calendar_service = get_calendar_service()
    meet_service = get_meet_service()
    if not calendar_service or not meet_service:
        return None, "Google Calendar or Meet is unavailable; check the OAuth configuration."

    try:
        space = meet_service.spaces().create(
            body={'config': {'accessType': 'RESTRICTED'}}
        ).execute()
        if space.get('config', {}).get('accessType') != 'RESTRICTED':
            logger.error("Google Meet did not apply the requested restricted access policy")
            return None, "Google Meet could not confirm restricted access for this meeting."

        meet_link = space.get('meetingUri')
        space_name = space.get('name')
        if not meet_link or not space_name:
            return None, "Google Meet did not return a usable meeting space."

        for email in invited_emails:
            meet_service.spaces().members().create(
                parent=space_name,
                body={'email': email},
            ).execute()

        event = {
            'summary': summary,
            'description': f'Private EyeSphere online session. Join: {meet_link}',
            'location': meet_link,
            'start': {
                'dateTime': start_dt.isoformat(),
                'timeZone': config('TIME_ZONE', default='UTC'),
            },
            'end': {
                'dateTime': end_dt.isoformat(),
                'timeZone': config('TIME_ZONE', default='UTC'),
            },
            'attendees': [{'email': email} for email in invited_emails],
            'guestsCanInviteOthers': False,
            'guestsCanModify': False,
            'guestsCanSeeOtherGuests': False,
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'email', 'minutes': 24 * 60},
                    {'method': 'popup', 'minutes': 30},
                ],
            },
        }

        calendar_service.events().insert(
            calendarId=config('GOOGLE_CALENDAR_ID', default='primary'),
            body=event,
            sendUpdates='all',
        ).execute()
        return meet_link, None
    except Exception:
        logger.exception("Could not create the restricted Google Meet appointment")
        return None, "Google Meet or Calendar could not create the appointment."
