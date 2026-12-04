"""Daily.co WebRTC room and meeting token provisioning for scheduled interviews."""
from __future__ import annotations

import logging
import time
import uuid
from typing import Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def create_or_get_daily_room(application) -> Optional[str]:
    """Return an existing Daily.co room URL or provision a private room for the application.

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
        'privacy': 'private',
        'properties': {
            'max_participants': 2,
            'enable_chat': False,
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


def create_daily_meeting_token(room_name: str, user_name: str, is_owner: bool = False) -> Optional[str]:
    """Mint a short-lived Daily.co meeting token scoped to a single interview participant."""
    daily_api_key = getattr(settings, 'DAILY_API_KEY', '') or ''
    if not daily_api_key or not room_name:
        return None

    payload = {
        'properties': {
            'room_name': room_name,
            'user_name': user_name,
            'is_owner': is_owner,
            'exp': int(time.time()) + 7200,
        }
    }
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {daily_api_key}',
    }

    try:
        response = requests.post(
            'https://api.daily.co/v1/meeting-tokens',
            json=payload,
            headers=headers,
            timeout=8,
        )
        if response.ok:
            return response.json().get('token') or None
        logger.warning("Daily.co token API returned status %s: %s", response.status_code, response.text[:200])
    except requests.RequestException as exc:
        logger.warning("Failed to create Daily.co meeting token: %s", exc)

    return None


def get_interview_embed_url(application, user, is_owner: bool = False) -> Optional[str]:
    """Return a participant-scoped Daily.co embed URL, or None in local preview mode."""
    room_url = create_or_get_daily_room(application)
    if not room_url:
        return None

    token = create_daily_meeting_token(
        room_name=application.interview_room_name,
        user_name=user.username,
        is_owner=is_owner,
    )
    if token:
        separator = '&' if '?' in room_url else '?'
        return f"{room_url}{separator}t={token}"
    return room_url
