"""Daily.co WebRTC room provisioning for scheduled interviews."""
from __future__ import annotations

import logging
import time
import uuid
from typing import Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def create_or_get_daily_room(application) -> Optional[str]:
    """Return an existing Daily.co room URL or provision a new one for the application.

    Returns ``None`` when ``DAILY_API_KEY`` is not configured or the Daily.co API fails,
    allowing the interview view to gracefully fall back to local preview mode.
    """
    if application.interview_room_url:
        return application.interview_room_url

    daily_api_key = getattr(settings, 'DAILY_API_KEY', '') or ''
    if not daily_api_key:
        return None

    room_name = application.interview_room_name or f"findmyhometutor-{application.id}-{uuid.uuid4().hex[:8]}"
    payload = {
        'name': room_name,
        'privacy': 'public',
        'properties': {
            'max_participants': 2,
            'exp': int(time.time()) + 86400,
        },
    }
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {daily_api_key}',
    }

    try:
        response = requests.post(
            'https://api.daily.co/v1/rooms',
            json=payload,
            headers=headers,
            timeout=8,
        )
        if response.ok:
            data = response.json()
            room_url = data.get('url', '')
            if room_url:
                application.interview_room_name = data.get('name', room_name)
                application.interview_room_url = room_url
                application.save(update_fields=['interview_room_name', 'interview_room_url', 'updated_at'])
                return room_url
        else:
            logger.warning("Daily.co API returned status %s: %s", response.status_code, response.text[:200])
    except requests.RequestException as exc:
        logger.warning("Failed to provision Daily.co room: %s", exc)

    return None
