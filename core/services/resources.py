"""External and curated learning resource retrieval with DB caching and fallbacks."""

from datetime import timedelta
import logging
import os
import time
from urllib.parse import quote

import httpx
from django.utils import timezone

from core.models import ResourceCache, SkillIndiaResource

logger = logging.getLogger(__name__)

YOUTUBE_SEARCH_URL = 'https://www.googleapis.com/youtube/v3/search'
WIKIPEDIA_API_URL = 'https://en.wikipedia.org/w/api.php'
WIKIPEDIA_SUMMARY_URL = 'https://en.wikipedia.org/api/rest_v1/page/summary/'
WIKIPEDIA_USER_AGENT = 'HerAscend/1.0 (https://github.com/varun05126/skillher; support@herascend.local)'

YOUTUBE_CACHE_TTL = timedelta(hours=24)
WIKIPEDIA_CACHE_TTL = timedelta(days=7)
HTTP_TIMEOUT_SECONDS = 8.0


def _normalize_query_key(text):
    """Normalize query text into a consistent, lowercase cache key."""
    return ' '.join((text or '').strip().lower().split())[:255]


def build_search_terms(skill_name='', career_goal='', interests=''):
    """Build sanitized search terms using only skill, goal, and interest fields (never PII)."""
    terms = []
    for raw in (skill_name, career_goal):
        cleaned = ' '.join((raw or '').strip().split())
        if cleaned and cleaned.lower() not in {t.lower() for t in terms}:
            terms.append(cleaned)

    for part in (interests or '').split(','):
        cleaned = ' '.join(part.strip().split())
        if cleaned and cleaned.lower() not in {t.lower() for t in terms}:
            terms.append(cleaned)
        if len(terms) >= 4:
            break

    return terms


def _get_cached(source, query_key, allow_expired=False):
    """Return cached payload for (source, query_key), or None if unavailable."""
    if not query_key:
        return None
    entry = ResourceCache.objects.filter(source=source, query_key=query_key).first()
    if not entry:
        return None
    if not allow_expired and entry.expires_at <= timezone.now():
        return None
    return entry.payload


def _set_cached(source, query_key, payload, ttl):
    """Persist a public API response in ResourceCache with an expiry timestamp."""
    if not query_key:
        return
    ResourceCache.objects.update_or_create(
        source=source,
        query_key=query_key,
        defaults={
            'payload': payload,
            'expires_at': timezone.now() + ttl,
        },
    )


def _http_get_json(url, params=None, headers=None, retries=1):
    """Perform a GET request with timeout and bounded retry/backoff on transient errors."""
    last_exc = None
    for attempt in range(retries + 1):
        try:
            response = httpx.get(
                url,
                params=params,
                headers=headers,
                timeout=HTTP_TIMEOUT_SECONDS,
                follow_redirects=True,
            )
            if response.status_code in (429, 403):
                logger.warning('External API returned status %s for %s', response.status_code, url)
                return None, response.status_code
            if response.status_code >= 500 and attempt < retries:
                time.sleep(0.4 * (attempt + 1))
                continue
            response.raise_for_status()
            return response.json(), response.status_code
        except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(0.4 * (attempt + 1))
                continue
    logger.warning('External API request failed for %s: %s', url, type(last_exc).__name__)
    return None, None


def fetch_youtube_resources(query, max_results=4):
    """Fetch safe-searched YouTube video tutorials with DB caching and fallback."""
    query_key = _normalize_query_key(query)
    if not query_key:
        return []

    cached = _get_cached('youtube', query_key, allow_expired=False)
    if cached is not None:
        return cached[:max_results]

    api_key = os.environ.get('YOUTUBE_API_KEY', '').strip()
    if not api_key:
        logger.warning('YOUTUBE_API_KEY is not configured; using cached/empty YouTube results.')
        stale = _get_cached('youtube', query_key, allow_expired=True)
        return (stale or [])[:max_results]

    params = {
        'part': 'snippet',
        'q': f'{query} tutorial',
        'type': 'video',
        'safeSearch': 'strict',
        'maxResults': min(max(1, max_results), 10),
        'relevanceLanguage': 'en',
        'key': api_key,
    }
    data, status_code = _http_get_json(YOUTUBE_SEARCH_URL, params=params, retries=1)
    if not isinstance(data, dict):
        stale = _get_cached('youtube', query_key, allow_expired=True)
        return (stale or [])[:max_results]

    results = []
    for item in data.get('items', []):
        video_id = (item.get('id') or {}).get('videoId', '').strip()
        snippet = item.get('snippet') or {}
        if not video_id:
            continue
        thumbnails = snippet.get('thumbnails') or {}
        thumb_url = (
            (thumbnails.get('medium') or {}).get('url')
            or (thumbnails.get('high') or {}).get('url')
            or (thumbnails.get('default') or {}).get('url')
            or ''
        )
        results.append({
            'title': (snippet.get('title') or 'YouTube Tutorial').strip(),
            'channel': (snippet.get('channelTitle') or 'YouTube').strip(),
            'thumbnail': thumb_url,
            'link': f'https://www.youtube.com/watch?v={video_id}',
        })

    _set_cached('youtube', query_key, results, YOUTUBE_CACHE_TTL)
    return results[:max_results]


def fetch_wikipedia_summary(topic):
    """Fetch a short Wikipedia summary and official source link with proper User-Agent."""
    query_key = _normalize_query_key(topic)
    if not query_key:
        return None

    cached = _get_cached('wikipedia', query_key, allow_expired=False)
    if cached is not None:
        return cached or None

    headers = {'User-Agent': WIKIPEDIA_USER_AGENT, 'Accept': 'application/json'}
    search_params = {
        'action': 'query',
        'list': 'search',
        'srsearch': topic,
        'srlimit': 1,
        'format': 'json',
    }
    search_data, _ = _http_get_json(WIKIPEDIA_API_URL, params=search_params, headers=headers, retries=1)
    if not isinstance(search_data, dict):
        stale = _get_cached('wikipedia', query_key, allow_expired=True)
        return stale or None

    search_hits = (search_data.get('query') or {}).get('search') or []
    if not search_hits:
        _set_cached('wikipedia', query_key, {}, WIKIPEDIA_CACHE_TTL)
        return None

    page_title = (search_hits[0].get('title') or '').strip()
    if not page_title:
        return None

    summary_url = f'{WIKIPEDIA_SUMMARY_URL}{quote(page_title.replace(" ", "_"), safe="")}'
    summary_data, _ = _http_get_json(summary_url, headers=headers, retries=1)
    if not isinstance(summary_data, dict) or not summary_data.get('extract'):
        stale = _get_cached('wikipedia', query_key, allow_expired=True)
        return stale or None

    desktop_url = ((summary_data.get('content_urls') or {}).get('desktop') or {}).get('page')
    canonical_link = desktop_url or f'https://en.wikipedia.org/wiki/{quote(page_title.replace(" ", "_"))}'
    extract = summary_data.get('extract', '').strip()
    if len(extract) > 400:
        extract = extract[:397].rsplit(' ', 1)[0] + '...'

    payload = {
        'title': summary_data.get('title') or page_title,
        'summary': extract,
        'link': canonical_link,
    }
    _set_cached('wikipedia', query_key, payload, WIKIPEDIA_CACHE_TTL)
    return payload


def fetch_skill_india_resources(terms, limit=4):
    """Return matching admin-managed NSDC / Skill India official resources (no scraping)."""
    active = list(SkillIndiaResource.objects.filter(is_active=True))
    if not active:
        return []

    tokens = set()
    for term in terms:
        for word in term.lower().replace(',', ' ').split():
            if len(word) >= 2:
                tokens.add(word)

    scored = []
    for res in active:
        haystack = f'{res.title} {res.category} {res.description}'.lower()
        score = sum(1 for tok in tokens if tok in haystack)
        scored.append((score, res))

    scored.sort(key=lambda pair: (-pair[0], pair[1].title))
    selected = [res for _, res in scored[:limit]]

    return [
        {
            'title': res.title,
            'organization': res.organization,
            'resource_type': res.get_resource_type_display(),
            'description': res.description,
            'link': res.official_url,
            'last_verified': res.last_verified.isoformat(),
        }
        for res in selected
    ]


def retrieve_learning_resources(skill_name='', career_goal='', interests='', max_youtube=4):
    """Retrieve YouTube, Wikipedia, and NSDC/Skill India resources with per-source fault isolation."""
    terms = build_search_terms(skill_name=skill_name, career_goal=career_goal, interests=interests)
    primary_query = terms[0] if terms else 'career skill development'

    youtube_items = []
    try:
        youtube_items = fetch_youtube_resources(primary_query, max_results=max_youtube)
    except Exception as exc:
        logger.warning('YouTube retrieval failed: %s', type(exc).__name__)

    wikipedia_items = []
    for term in terms[:2]:
        try:
            summary = fetch_wikipedia_summary(term)
            if summary and summary.get('link') not in {w['link'] for w in wikipedia_items}:
                wikipedia_items.append(summary)
        except Exception as exc:
            logger.warning('Wikipedia retrieval failed for %s: %s', term, type(exc).__name__)

    nsdc_items = []
    try:
        nsdc_items = fetch_skill_india_resources(terms, limit=4)
    except Exception as exc:
        logger.warning('Skill India retrieval failed: %s', type(exc).__name__)

    allowed_links = set()
    for item in youtube_items:
        if item.get('link'):
            allowed_links.add(item['link'])
    for item in wikipedia_items:
        if item.get('link'):
            allowed_links.add(item['link'])
    for item in nsdc_items:
        if item.get('link'):
            allowed_links.add(item['link'])

    return {
        'terms': terms,
        'youtube': youtube_items,
        'wikipedia': wikipedia_items,
        'nsdc': nsdc_items,
        'allowed_links': sorted(allowed_links),
    }
