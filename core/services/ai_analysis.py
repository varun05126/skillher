"""Groq AI analysis, JSON validation, link allowlisting, and DB persistence."""

from datetime import timedelta
import json
import logging
import os
import re
import uuid

import groq
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.models import (
    AIRateLimit,
    CareerGuidance,
    LearningRoadmap,
    Recommendation,
    RoadmapWeek,
    SkillAssessment,
)

logger = logging.getLogger(__name__)

AI_RATE_LIMIT_SECONDS = 120

SDG_LINKS = [
    {
        'number': 4,
        'title': 'SDG 4: Quality Education',
        'url': 'https://sdgs.un.org/goals/goal4',
    },
    {
        'number': 5,
        'title': 'SDG 5: Gender Equality',
        'url': 'https://sdgs.un.org/goals/goal5',
    },
    {
        'number': 8,
        'title': 'SDG 8: Decent Work and Economic Growth',
        'url': 'https://sdgs.un.org/goals/goal8',
    },
]


def parse_groq_json(response_text):
    """Parse JSON from a Groq response, stripping optional markdown code fences."""
    if not response_text:
        raise json.JSONDecodeError('Empty response', '', 0)
    text = response_text.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
    return json.loads(text)


def check_ai_rate_limit(user, action='ai_generate', cooldown_seconds=AI_RATE_LIMIT_SECONDS):
    """Check whether user is within the 1-per-2-minutes rate limit without consuming it."""
    now = timezone.now()
    record = AIRateLimit.objects.filter(user=user, action=action).first()
    if record:
        elapsed = (now - record.last_requested_at).total_seconds()
        if elapsed < cooldown_seconds:
            remaining = max(1, int(cooldown_seconds - elapsed))
            return False, remaining
    return True, 0


def record_ai_rate_limit(user, action='ai_generate'):
    """Record a successful AI generation timestamp across all server workers."""
    now = timezone.now()
    with transaction.atomic():
        AIRateLimit.objects.update_or_create(
            user=user,
            action=action,
            defaults={'last_requested_at': now},
        )


def check_and_consume_ai_rate_limit(user, action='ai_generate', cooldown_seconds=AI_RATE_LIMIT_SECONDS):
    """Enforce a cross-worker 1-per-2-minutes rate limit per user using the database."""
    allowed, remaining = check_ai_rate_limit(user, action=action, cooldown_seconds=cooldown_seconds)
    if not allowed:
        return False, remaining
    record_ai_rate_limit(user, action=action)
    return True, 0


def build_ai_context(profile, latest_assessment, all_assessments, resources):
    """Build a PII-free context string from profile, assessments, and retrieved resources."""
    exp_map = dict(SkillAssessment.YEARS_OF_EXPERIENCE_CHOICES)
    assessed_skills = [f'{a.skill_name} ({a.get_self_rated_level_display()}, {a.proficiency}%)' for a in all_assessments[:8]]

    resource_lines = []
    for item in resources.get('youtube', [])[:4]:
        resource_lines.append(f"- [YouTube] {item['title']} by {item['channel']} | {item['link']}")
    for item in resources.get('wikipedia', [])[:2]:
        resource_lines.append(f"- [Wikipedia] {item['title']}: {item['summary'][:160]} | {item['link']}")
    for item in resources.get('nsdc', [])[:4]:
        resource_lines.append(f"- [NSDC/Skill India] {item['title']} ({item['organization']}): {item['link']}")

    if not resource_lines:
        resource_lines.append('- No external resources retrieved.')

    return (
        'PROFILE (no PII):\n'
        f"- Education: {profile.education or 'Not specified'}\n"
        f"- Interests: {profile.interests or 'Not specified'}\n"
        f"- Career goal: {profile.career_goal or 'Not specified'}\n"
        f"- Experience level: {profile.get_experience_level_display() if profile.experience_level else 'Not specified'}\n\n"
        'LATEST SKILL ASSESSMENT:\n'
        f"- Skill: {latest_assessment.skill_name}\n"
        f"- Self-rated level: {latest_assessment.get_self_rated_level_display()}\n"
        f"- Years of experience: {exp_map.get(latest_assessment.years_of_experience, 'Not specified') if latest_assessment.years_of_experience is not None else 'Not specified'}\n"
        f"- Confidence level: {latest_assessment.confidence_level}/5\n"
        f"- Frequency of use: {latest_assessment.frequency_use or 'Not specified'}\n"
        f"- Formal training: {'Yes' if latest_assessment.formal_training else 'No'}\n"
        f"- Proficiency: {latest_assessment.proficiency}%\n"
        f"- Primary goal: {latest_assessment.primary_goal or 'Not specified'}\n"
        f"- All assessed skills: {', '.join(assessed_skills) if assessed_skills else 'None'}\n\n"
        'RETRIEVED VERIFIED RESOURCES (use ONLY links from this list):\n'
        + '\n'.join(resource_lines)
    )


def filter_allowed_links(candidate_links, allowed_links):
    """Keep only https/http URLs present in the retrieved allowed_links set."""
    if not isinstance(candidate_links, list):
        return []
    allowed_set = set(allowed_links or [])
    cleaned = []
    for raw in candidate_links:
        url = str(raw or '').strip()
        if (url.startswith('https://') or url.startswith('http://')) and url in allowed_set and url not in cleaned:
            cleaned.append(url)
    return cleaned


def _build_link_lookup(resources):
    """Map retrieved URLs to display metadata (title, source, thumbnail)."""
    lookup = {}
    for item in resources.get('youtube', []):
        lookup[item['link']] = {
            'title': item['title'],
            'source': 'YouTube',
            'channel': item.get('channel', ''),
            'thumbnail': item.get('thumbnail', ''),
            'link': item['link'],
        }
    for item in resources.get('wikipedia', []):
        lookup[item['link']] = {
            'title': item['title'],
            'source': 'Wikipedia',
            'link': item['link'],
        }
    for item in resources.get('nsdc', []):
        lookup[item['link']] = {
            'title': item['title'],
            'source': 'NSDC / Skill India',
            'last_verified': item.get('last_verified', ''),
            'link': item['link'],
        }
    return lookup


def call_groq_json(client, system_prompt, user_prompt, max_completion_tokens=2048):
    """Call Groq with GROQ_MODEL and return validated JSON dict."""
    completion = client.chat.completions.create(
        messages=[
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_prompt},
        ],
        model=settings.GROQ_MODEL,
        temperature=0.7,
        max_completion_tokens=max_completion_tokens,
        response_format={'type': 'json_object'},
    )
    data = parse_groq_json(completion.choices[0].message.content)
    if not isinstance(data, dict):
        raise ValueError('Groq response JSON must be an object.')
    return data


def _clean_str_list(value, limit=8):
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item or '').strip()][:limit]


def generate_recommendations_batch(client, user, profile, latest_assessment, all_assessments, resources):
    """Generate and persist a new Recommendation batch without deleting history."""
    ai_context = build_ai_context(profile, latest_assessment, all_assessments, resources)
    prompt = (
        f'{ai_context}\n\n'
        'Return a JSON object with these exact keys:\n'
        '1. "current_skills": array of strings\n'
        '2. "missing_skills": array of strings (skill gaps)\n'
        '3. "top_skills": array of 3-5 objects {"skill": string, "reason": string, "priority": "High"|"Medium"|"Low"}\n'
        '4. "career_readiness": integer 0-100\n'
        '5. "next_steps": array of actionable strings\n'
        '6. "recommended_links": array of URLs chosen ONLY from RETRIEVED VERIFIED RESOURCES above\n'
    )
    data = call_groq_json(
        client,
        'You are an AI assistant for HerAscend providing skills gap analysis and personalized skill recommendations for women. Never invent URLs.',
        prompt,
        max_completion_tokens=2048,
    )

    current_skills = _clean_str_list(data.get('current_skills'))
    missing_skills = _clean_str_list(data.get('missing_skills'))
    next_steps = _clean_str_list(data.get('next_steps'))

    top_skills = []
    for item in (data.get('top_skills') if isinstance(data.get('top_skills'), list) else [])[:5]:
        if isinstance(item, dict) and item.get('skill'):
            top_skills.append({
                'skill': str(item.get('skill', '')).strip(),
                'reason': str(item.get('reason', '')).strip(),
                'priority': str(item.get('priority', 'High')).strip() or 'High',
            })

    try:
        career_readiness = max(0, min(100, int(data.get('career_readiness', 0))))
    except (TypeError, ValueError):
        career_readiness = 0

    validated_links = filter_allowed_links(data.get('recommended_links'), resources.get('allowed_links'))
    batch_id = uuid.uuid4()
    shared_meta = {
        'resources': {
            'youtube': resources.get('youtube', []),
            'wikipedia': resources.get('wikipedia', []),
            'nsdc': resources.get('nsdc', []),
            'validated_links': validated_links,
        },
        'top_skills': top_skills,
        'career_readiness': career_readiness,
    }

    with transaction.atomic():
        if current_skills:
            Recommendation.objects.create(
                user=user,
                batch_id=batch_id,
                title='Current Skills',
                description='\n'.join(f'• {s}' for s in current_skills),
                metadata=shared_meta,
                source='groq_analysis',
            )
        if missing_skills:
            Recommendation.objects.create(
                user=user,
                batch_id=batch_id,
                title='Missing Skills',
                description='\n'.join(f'• {s}' for s in missing_skills),
                metadata=shared_meta,
                source='groq_analysis',
            )
        if top_skills:
            lines = [f"• {t['skill']} ({t['priority']}): {t['reason']}" for t in top_skills]
            Recommendation.objects.create(
                user=user,
                batch_id=batch_id,
                title='Recommended Skills to Learn',
                description='\n'.join(lines),
                metadata=shared_meta,
                source='groq_analysis',
            )
        Recommendation.objects.create(
            user=user,
            batch_id=batch_id,
            title='Career Readiness',
            description=f'{career_readiness}% ready for your career goals',
            metadata=shared_meta,
            source='groq_analysis',
        )
        if next_steps:
            Recommendation.objects.create(
                user=user,
                batch_id=batch_id,
                title='Next Steps',
                description='\n'.join(f'• {s}' for s in next_steps),
                metadata=shared_meta,
                source='groq_analysis',
            )

    return batch_id


def generate_roadmap_batch(client, user, profile, latest_assessment, all_assessments, resources):
    """Generate and persist a week-by-week LearningRoadmap in the database."""
    ai_context = build_ai_context(profile, latest_assessment, all_assessments, resources)
    prompt = (
        f'{ai_context}\n\n'
        'Create a week-by-week personalized learning roadmap (4 to 8 weeks).\n'
        'Return a JSON object with:\n'
        '1. "roadmap_title": string\n'
        '2. "final_goal": string\n'
        '3. "total_duration": string (e.g., "6 weeks")\n'
        '4. "weeks": array of objects, each with:\n'
        '   - "week_number": integer (1, 2, ...)\n'
        '   - "title": string\n'
        '   - "description": string\n'
        '   - "estimated_time": string (e.g., "5-6 hours")\n'
        '   - "resource_links": array of URLs chosen ONLY from RETRIEVED VERIFIED RESOURCES above\n'
    )
    data = call_groq_json(
        client,
        'You are an expert learning architect for HerAscend creating week-by-week roadmaps for women. Never invent URLs.',
        prompt,
        max_completion_tokens=2500,
    )

    raw_weeks = data.get('weeks') if isinstance(data.get('weeks'), list) else data.get('steps', [])
    if not isinstance(raw_weeks, list) or not raw_weeks:
        raise ValueError('Groq roadmap response did not contain any weeks.')

    link_lookup = _build_link_lookup(resources)
    allowed_links = resources.get('allowed_links', [])

    with transaction.atomic():
        roadmap = LearningRoadmap.objects.create(
            user=user,
            title=str(data.get('roadmap_title') or 'Your Learning Journey')[:255],
            final_goal=str(data.get('final_goal') or profile.career_goal or 'Career Readiness')[:255],
            total_duration=str(data.get('total_duration') or f'{len(raw_weeks)} weeks')[:100],
            resources_snapshot={
                'youtube': resources.get('youtube', []),
                'wikipedia': resources.get('wikipedia', []),
                'nsdc': resources.get('nsdc', []),
            },
        )
        for idx, week in enumerate(raw_weeks[:12], start=1):
            if not isinstance(week, dict):
                continue
            valid_urls = filter_allowed_links(
                week.get('resource_links') or week.get('resources'),
                allowed_links,
            )
            attached_resources = [link_lookup[u] for u in valid_urls if u in link_lookup]
            RoadmapWeek.objects.create(
                roadmap=roadmap,
                week_number=idx,
                title=str(week.get('title') or f'Week {idx}')[:255],
                description=str(week.get('description') or 'Develop core competencies.'),
                estimated_time=str(week.get('estimated_time') or '1 week')[:100],
                resources=attached_resources,
            )
    return roadmap


def generate_career_guidance_batch(client, user, profile, latest_assessment, all_assessments, resources):
    """Generate and persist CareerGuidance with job roles, growth paths, and SDG 4/5/8."""
    ai_context = build_ai_context(profile, latest_assessment, all_assessments, resources)
    prompt = (
        f'{ai_context}\n\n'
        'Provide realistic career guidance aligned with UN Sustainable Development Goals 4 (Quality Education), 5 (Gender Equality), and 8 (Decent Work and Economic Growth).\n'
        'Return a JSON object with:\n'
        '1. "summary": short encouraging career outlook string\n'
        '2. "job_roles": array of 3-4 objects {"role": string, "description": string, "why_fit": string}\n'
        '3. "growth_paths": array of 3-4 objects {"stage": string, "timeline": string, "focus": string}\n'
        '4. "sdg_notes": {"sdg4": string, "sdg5": string, "sdg8": string}\n'
    )
    data = call_groq_json(
        client,
        'You are a career advisor for HerAscend providing realistic career guidance for women. Do not promise job placement.',
        prompt,
        max_completion_tokens=2048,
    )

    job_roles = []
    for item in (data.get('job_roles') if isinstance(data.get('job_roles'), list) else [])[:5]:
        if isinstance(item, dict) and item.get('role'):
            job_roles.append({
                'role': str(item.get('role', '')).strip(),
                'description': str(item.get('description', '')).strip(),
                'why_fit': str(item.get('why_fit', '')).strip(),
            })

    growth_paths = []
    for item in (data.get('growth_paths') if isinstance(data.get('growth_paths'), list) else [])[:5]:
        if isinstance(item, dict) and item.get('stage'):
            growth_paths.append({
                'stage': str(item.get('stage', '')).strip(),
                'timeline': str(item.get('timeline', '')).strip(),
                'focus': str(item.get('focus', '')).strip(),
            })

    sdg_notes = data.get('sdg_notes') if isinstance(data.get('sdg_notes'), dict) else {}
    sdg_alignment = []
    for sdg in SDG_LINKS:
        key = f"sdg{sdg['number']}"
        sdg_alignment.append({
            'number': sdg['number'],
            'title': sdg['title'],
            'url': sdg['url'],
            'note': str(sdg_notes.get(key) or 'Supports inclusive skill growth and career readiness.').strip(),
        })

    guidance = CareerGuidance.objects.create(
        user=user,
        summary=str(data.get('summary') or 'Personalized AI career guidance based on your profile and assessments.').strip(),
        job_roles=job_roles,
        growth_paths=growth_paths,
        sdg_alignment=sdg_alignment,
        resources_snapshot={
            'youtube': resources.get('youtube', []),
            'wikipedia': resources.get('wikipedia', []),
            'nsdc': resources.get('nsdc', []),
        },
    )
    return guidance
