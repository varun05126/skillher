"""Shared database-backed rate limiting across all server workers."""

import hashlib

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.models import RequestRateLimit


def get_client_ip(request):
    """Extract client IP safely behind Render's proxy using the right-most appended hop."""
    xff = (request.META.get('HTTP_X_FORWARDED_FOR') or '').strip()
    if xff:
        # Proxies append the true peer IP to the right; reading index -1 prevents
        # attackers from spoofing the left-most header value to bypass rate limits.
        hops = [part.strip() for part in xff.split(',') if part.strip()]
        if hops:
            return hops[-1][:64]
    return (request.META.get('REMOTE_ADDR') or 'unknown').strip()[:64]


def check_shared_rate_limit(request, scope, max_attempts=10, window_seconds=300):
    """Increment and check rate limit for (scope, client_ip); returns (allowed, retry_after_seconds)."""
    ip = get_client_ip(request)
    ip_hash = hashlib.sha256(ip.encode('utf-8')).hexdigest()[:24]
    key = f'{scope}:{ip_hash}'
    now = timezone.now()

    with transaction.atomic():
        record = RequestRateLimit.objects.select_for_update().filter(key=key).first()
        if record is None:
            try:
                with transaction.atomic():
                    RequestRateLimit.objects.create(key=key, attempts=1, window_started_at=now)
                    return True, 0
            except IntegrityError:
                record = RequestRateLimit.objects.select_for_update().get(key=key)

        elapsed = (now - record.window_started_at).total_seconds()
        if elapsed >= window_seconds:
            record.attempts = 1
            record.window_started_at = now
            record.save(update_fields=['attempts', 'window_started_at', 'updated_at'])
            return True, 0

        if record.attempts >= max_attempts:
            retry_after = max(1, int(window_seconds - elapsed))
            return False, retry_after

        record.attempts += 1
        record.save(update_fields=['attempts', 'updated_at'])
        return True, 0
