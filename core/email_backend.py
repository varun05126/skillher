"""HTTPS email relay backend for Render deployments where outbound SMTP is blocked."""

import logging

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
import httpx

logger = logging.getLogger(__name__)

RELAY_TIMEOUT_SECONDS = 10.0


def is_email_configured():
    """Return True if an active email delivery mechanism is configured."""
    backend = (getattr(settings, 'EMAIL_BACKEND', '') or '').strip()
    if backend.endswith('locmem.EmailBackend') or backend.endswith('console.EmailBackend'):
        return True
    if backend.endswith('RelayEmailBackend'):
        url = (getattr(settings, 'EMAIL_RELAY_URL', '') or '').strip()
        secret = (getattr(settings, 'EMAIL_RELAY_SECRET', '') or '').strip()
        return bool(url and secret)
    if backend.endswith('smtp.EmailBackend'):
        return bool((getattr(settings, 'EMAIL_HOST', '') or '').strip())
    return False


class RelayEmailBackend(BaseEmailBackend):
    """Send emails via the Vercel Nodemailer HTTPS relay endpoint."""

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        relay_url = (getattr(settings, 'EMAIL_RELAY_URL', '') or '').strip()
        relay_secret = (getattr(settings, 'EMAIL_RELAY_SECRET', '') or '').strip()
        if not relay_url or not relay_secret:
            logger.error('RelayEmailBackend is missing EMAIL_RELAY_URL or EMAIL_RELAY_SECRET.')
            if not self.fail_silently:
                raise RuntimeError('Email relay is not configured.')
            return 0

        if not settings.DEBUG and not relay_url.startswith('https://'):
            logger.error('EMAIL_RELAY_URL must use https:// in production.')
            if not self.fail_silently:
                raise RuntimeError('EMAIL_RELAY_URL must use https:// in production.')
            return 0

        sent_count = 0
        for message in email_messages:
            recipients = list(message.to or [])
            if not recipients:
                continue

            html_body = ''
            for alt_content, mimetype in getattr(message, 'alternatives', []):
                if mimetype == 'text/html':
                    html_body = alt_content
                    break

            payload = {
                'to': recipients[0],
                'subject': str(message.subject or '')[:200],
                'text': str(message.body or '')[:20000],
            }
            if html_body:
                payload['html'] = str(html_body)[:50000]

            try:
                response = httpx.post(
                    relay_url,
                    json=payload,
                    headers={
                        'x-relay-secret': relay_secret,
                        'Content-Type': 'application/json',
                    },
                    timeout=RELAY_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                sent_count += 1
            except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError) as exc:
                status = getattr(getattr(exc, 'response', None), 'status_code', None)
                logger.error('Email relay delivery failed (%s, status=%s).', type(exc).__name__, status)
                if not self.fail_silently:
                    raise RuntimeError('Email relay delivery failed.') from None

        return sent_count
