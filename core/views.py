import json
import logging
import os
import re
import uuid

import groq
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import LoginView, PasswordResetView
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views import View
from django.views.decorators.http import require_POST

from .email_backend import is_email_configured
from .forms import (
    BootstrapAuthenticationForm,
    BootstrapUserCreationForm,
    DeleteAccountForm,
    HerAscendPasswordResetForm,
    ProfileForm,
    ResendVerificationForm,
    SkillAssessmentForm,
)
from .models import (
    Bookmark,
    CareerGuidance,
    LearningRoadmap,
    Profile,
    Recommendation,
    RoadmapWeek,
    SkillAssessment,
    SkillIndiaResource,
    WatchedVideo,
)
from .services.ai_analysis import (
    check_ai_rate_limit,
    generate_career_guidance_batch,
    generate_recommendations_batch,
    generate_roadmap_batch,
    record_ai_rate_limit,
)
from .services.rate_limit import check_shared_rate_limit
from .services.resources import fetch_skill_india_resources, retrieve_learning_resources

logger = logging.getLogger(__name__)


def _get_groq_client(request):
    """Return an initialized Groq client or None if GROQ_API_KEY is missing."""
    api_key = os.environ.get('GROQ_API_KEY', '').strip()
    if not api_key:
        logger.warning('GROQ_API_KEY is not configured.')
        messages.error(request, 'AI service is not configured. Please contact support or set GROQ_API_KEY.')
        return None
    return groq.Groq(api_key=api_key, timeout=30.0)


def _handle_groq_error(request, exc, action_label):
    """Log an AI/API failure and show a safe, user-friendly error message."""
    logger.exception('Groq %s error: %s', action_label, exc)
    error_msg = str(exc).lower()
    if isinstance(exc, json.JSONDecodeError):
        messages.error(request, 'AI service returned an unexpected format. Previous results were kept.')
    elif isinstance(exc, groq.AuthenticationError) or 'api_key' in error_msg or 'authentication' in error_msg:
        messages.error(request, 'Authentication error with AI service. Previous results were kept.')
    elif isinstance(exc, groq.RateLimitError) or 'rate limit' in error_msg or '429' in error_msg:
        messages.error(request, 'AI service is temporarily busy. Previous results were kept.')
    elif isinstance(exc, groq.APITimeoutError) or 'timeout' in error_msg:
        messages.error(request, 'Request timed out. Previous results were kept.')
    elif isinstance(exc, (groq.APIConnectionError, groq.APIError)):
        messages.error(request, f'Unable to reach AI service to {action_label}. Previous results were kept.')
    else:
        messages.error(request, f'Unable to {action_label} at this time. Previous results were kept.')


def _prepare_ai_generation(request, redirect_name):
    """Validate assessment, API key, rate limit, and retrieve resources before calling Groq."""
    latest_assessment = SkillAssessment.objects.filter(user=request.user).order_by('-created_at').first()
    if not latest_assessment:
        messages.error(request, 'Please complete a skill assessment first.')
        return None, redirect('assessment')

    client = _get_groq_client(request)
    if client is None:
        return None, redirect(redirect_name)

    allowed, remaining = check_ai_rate_limit(request.user, action='ai_generate')
    if not allowed:
        messages.warning(
            request,
            f'Please wait {remaining} seconds before generating again (limit: 1 generation every 2 minutes).',
        )
        return None, redirect(redirect_name)

    profile, _ = Profile.objects.get_or_create(user=request.user)
    all_assessments = list(SkillAssessment.objects.filter(user=request.user).order_by('-created_at'))
    resources = retrieve_learning_resources(
        skill_name=latest_assessment.skill_name,
        career_goal=profile.career_goal,
        interests=profile.interests,
    )
    return (client, profile, latest_assessment, all_assessments, resources), None


def _send_verification_email(request, user):
    """Send an email verification link to the user via the configured email backend."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    verify_url = request.build_absolute_uri(
        reverse('verify_email', kwargs={'uidb64': uid, 'token': token})
    )
    greeting_name = user.first_name or user.username
    subject = 'Verify your HerAscend email address'
    body = (
        f"Hi {greeting_name},\n\n"
        f"Welcome to HerAscend! Please verify your email address by visiting the link below:\n\n"
        f"{verify_url}\n\n"
        f"If you did not create this account, you can ignore this email.\n"
    )
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )
    return 1


class RegisterView(View):
    template_name = 'register.html'

    def get(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        form = BootstrapUserCreationForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        allowed, retry_after = check_shared_rate_limit(request, 'register', max_attempts=5, window_seconds=600)
        if not allowed:
            messages.error(request, f'Too many registration attempts. Please try again in {retry_after} seconds.')
            return render(request, self.template_name, {'form': BootstrapUserCreationForm()}, status=429)
        form = BootstrapUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            if not getattr(settings, 'EMAIL_VERIFICATION_REQUIRED', True) or not is_email_configured():
                messages.success(request, 'Registration successful! You can now log in.')
                return redirect('login')
            try:
                sent = _send_verification_email(request, user)
            except Exception as exc:
                logger.exception('Failed to send verification email: %s', exc)
                sent = 0

            if not sent:
                messages.error(
                    request,
                    'Account created, but we could not send the verification email right now. Please use Resend Verification to try again.',
                )
            else:
                messages.success(
                    request,
                    'Registration successful! Please check your email to verify your account before logging in.',
                )
            return redirect('login')
        return render(request, self.template_name, {'form': form})


def verify_email(request, uidb64, token):
    """Verify a user's email address using the signed token."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        profile, _ = Profile.objects.get_or_create(user=user)
        if not profile.email_verified:
            profile.email_verified = True
            profile.save(update_fields=['email_verified'])
        messages.success(request, 'Your email has been verified! You can now log in.')
    else:
        messages.error(request, 'This verification link is invalid or has expired. Please request a new one.')
    return redirect('login')


def resend_verification(request):
    """Allow an unverified user to request a fresh verification email."""
    if request.method == 'POST':
        allowed, retry_after = check_shared_rate_limit(request, 'resend_verification', max_attempts=5, window_seconds=600)
        if not allowed:
            messages.error(request, f'Too many verification requests. Please try again in {retry_after} seconds.')
            return render(request, 'resend_verification.html', {'form': ResendVerificationForm()}, status=429)
        if not getattr(settings, 'EMAIL_VERIFICATION_REQUIRED', True) or not is_email_configured():
            messages.error(request, 'Email verification is currently unavailable.')
            return redirect('login')
        form = ResendVerificationForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            user = User.objects.filter(email__iexact=email).first()
            if user is not None:
                profile, _ = Profile.objects.get_or_create(user=user)
                if not profile.email_verified:
                    try:
                        _send_verification_email(request, user)
                    except Exception as exc:
                        logger.exception('Failed to resend verification email: %s', exc)
                        messages.error(
                            request,
                            'Unable to send verification email right now. Please try again later.',
                        )
                        return render(request, 'resend_verification.html', {'form': form})
            messages.success(
                request,
                'If an unverified account with that email exists, a new verification link has been sent.',
            )
            return redirect('login')
    else:
        form = ResendVerificationForm()
    return render(request, 'resend_verification.html', {'form': form})


def home(request):
    return render(request, 'home.html')


def health_check(request):
    """Lightweight health endpoint without database queries."""
    return JsonResponse({'status': 'ok', 'service': 'herascend'})


@login_required
def dashboard(request):
    try:
        profile = request.user.profile
    except Profile.DoesNotExist:
        return redirect('profile')

    all_assessments = list(SkillAssessment.objects.filter(user=request.user).order_by('-created_at'))
    latest_assessment = all_assessments[0] if all_assessments else None
    assessment_count = len(all_assessments)

    latest_rec = Recommendation.objects.filter(user=request.user).order_by('-created_at').first()
    recommendation_batches = Recommendation.objects.filter(user=request.user).values('batch_id').distinct().count()

    latest_roadmap = LearningRoadmap.objects.filter(user=request.user).prefetch_related('weeks').first()
    latest_guidance = CareerGuidance.objects.filter(user=request.user).first()

    # Build recent activity from assessments, recommendation batches, roadmaps, and guidance
    recent_activity = []
    for item in all_assessments[:3]:
        recent_activity.append({
            'type': 'assessment',
            'date': item.created_at,
            'description': f'Assessed {item.skill_name} skills',
            'level': item.get_self_rated_level_display(),
        })
    if latest_rec:
        recent_activity.append({
            'type': 'recommendation',
            'date': latest_rec.created_at,
            'description': 'Generated AI skills gap analysis',
            'level': 'HerAscend AI',
        })
    if latest_roadmap:
        recent_activity.append({
            'type': 'roadmap',
            'date': latest_roadmap.created_at,
            'description': f'Roadmap: {latest_roadmap.title}',
            'level': f'{latest_roadmap.completion_percentage}% complete',
        })
    recent_activity.sort(key=lambda x: x['date'], reverse=True)
    recent_activity = recent_activity[:5]

    progress_percentage = latest_assessment.proficiency if latest_assessment else 0
    roadmap_progress = latest_roadmap.completion_percentage if latest_roadmap else 0

    resources_snapshot = {}
    if latest_rec and isinstance(latest_rec.metadata, dict):
        resources_snapshot = latest_rec.metadata.get('resources') or {}
    elif latest_roadmap and isinstance(latest_roadmap.resources_snapshot, dict):
        resources_snapshot = latest_roadmap.resources_snapshot
    elif latest_guidance and isinstance(latest_guidance.resources_snapshot, dict):
        resources_snapshot = latest_guidance.resources_snapshot

    nsdc_resources = resources_snapshot.get('nsdc') or fetch_skill_india_resources(
        [profile.career_goal, profile.interests, latest_assessment.skill_name if latest_assessment else ''],
        limit=3,
    )

    context = {
        'profile': profile,
        'latest_assessment': latest_assessment,
        'all_assessments': all_assessments,
        'assessment_count': assessment_count,
        'recommendation_count': recommendation_batches,
        'latest_recommendation': latest_rec,
        'latest_roadmap': latest_roadmap,
        'roadmap_progress': roadmap_progress,
        'latest_guidance': latest_guidance,
        'youtube_resources': (resources_snapshot.get('youtube') or [])[:3],
        'wikipedia_resources': (resources_snapshot.get('wikipedia') or [])[:2],
        'nsdc_resources': nsdc_resources[:3],
        'recent_activity': recent_activity,
        'progress_percentage': progress_percentage,
    }
    return render(request, 'dashboard.html', context)


@login_required
def assessment(request):
    if request.method == 'POST':
        form = SkillAssessmentForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, 'Skill assessment saved successfully.')
            return redirect('dashboard')
    else:
        form = SkillAssessmentForm()
    return render(request, 'assessment.html', {'form': form, 'is_edit': False})


@login_required
def assessment_history(request):
    """List, search, filter, and paginate a user's skill assessments."""
    qs = SkillAssessment.objects.filter(user=request.user).order_by('-created_at')
    query = (request.GET.get('q') or '').strip()
    level = (request.GET.get('level') or '').strip()
    if query:
        qs = qs.filter(Q(skill_name__icontains=query) | Q(primary_goal__icontains=query))
    if level in {'beginner', 'intermediate', 'advanced'}:
        qs = qs.filter(self_rated_level=level)

    paginator = Paginator(qs, 8)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'assessment_history.html', {
        'page_obj': page_obj,
        'query': query,
        'level': level,
        'total_count': paginator.count,
    })


@login_required
def assessment_edit(request, assessment_id):
    """Edit an existing skill assessment owned by the logged-in user."""
    item = get_object_or_404(SkillAssessment, pk=assessment_id, user=request.user)
    if request.method == 'POST':
        form = SkillAssessmentForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f'Updated assessment for {item.skill_name}.')
            return redirect('assessment_history')
    else:
        form = SkillAssessmentForm(instance=item)
    return render(request, 'assessment.html', {'form': form, 'is_edit': True, 'assessment_obj': item})


@login_required
@require_POST
def assessment_delete(request, assessment_id):
    """Delete a skill assessment owned by the logged-in user."""
    item = get_object_or_404(SkillAssessment, pk=assessment_id, user=request.user)
    skill = item.skill_name
    item.delete()
    messages.success(request, f'Deleted assessment for {skill}.')
    return redirect('assessment_history')


@login_required
def recommendations(request):
    if request.method == 'POST':
        prepared, err_redirect = _prepare_ai_generation(request, 'recommendations')
        if err_redirect:
            return err_redirect
        client, profile, latest_assessment, all_assessments, resources = prepared

        try:
            batch_id = generate_recommendations_batch(
                client, request.user, profile, latest_assessment, all_assessments, resources
            )
            record_ai_rate_limit(request.user, action='ai_generate')
            messages.success(request, 'Generated new skills gap analysis and top skill recommendations.')
            return redirect(f"{reverse('recommendations')}?batch={batch_id}")
        except Exception as exc:
            _handle_groq_error(request, exc, 'generate analysis')
            return redirect('recommendations')

    # GET: show selected batch_id or latest batch, plus searchable/paginated history list
    query = (request.GET.get('q') or '').strip()
    category_filter = (request.GET.get('category') or '').strip()

    user_recs = Recommendation.objects.filter(user=request.user).order_by('-created_at')
    if query:
        matching_batches = set(
            str(b)
            for b in user_recs.filter(Q(title__icontains=query) | Q(description__icontains=query)).values_list('batch_id', flat=True)
        )
        user_recs = user_recs.filter(batch_id__in=matching_batches)
    if category_filter:
        matching_batches = set(
            str(b) for b in user_recs.filter(title__iexact=category_filter).values_list('batch_id', flat=True)
        )
        user_recs = user_recs.filter(batch_id__in=matching_batches)

    batches = []
    seen_batches = set()
    for rec in user_recs:
        bid = str(rec.batch_id)
        if bid not in seen_batches:
            seen_batches.add(bid)
            batches.append({'batch_id': bid, 'created_at': rec.created_at})

    batch_paginator = Paginator(batches, 5)
    batches_page = batch_paginator.get_page(request.GET.get('page'))

    raw_batch = (request.GET.get('batch') or '').strip()
    selected_batch_id = None
    if raw_batch:
        try:
            selected_batch_id = str(uuid.UUID(raw_batch))
        except ValueError:
            selected_batch_id = None
    if not selected_batch_id and batches:
        selected_batch_id = batches[0]['batch_id']
    analysis_items = (
        Recommendation.objects.filter(user=request.user, batch_id=selected_batch_id).order_by('title')
        if selected_batch_id
        else []
    )

    current_skills_item = None
    missing_skills_item = None
    recommended_skills_item = None
    career_readiness_item = None
    next_steps_item = None
    top_skills = []
    resources_snapshot = {}

    for item in analysis_items:
        if item.title == 'Current Skills':
            current_skills_item = item
        elif item.title == 'Missing Skills':
            missing_skills_item = item
        elif item.title == 'Recommended Skills to Learn':
            recommended_skills_item = item
        elif item.title == 'Career Readiness':
            career_readiness_item = item
        elif item.title == 'Next Steps':
            next_steps_item = item
        if isinstance(item.metadata, dict) and item.metadata:
            top_skills = item.metadata.get('top_skills') or top_skills
            resources_snapshot = item.metadata.get('resources') or resources_snapshot

    career_readiness_pct = 0
    if career_readiness_item and career_readiness_item.description:
        match = re.search(r'(\d+)', career_readiness_item.description)
        if match:
            career_readiness_pct = max(0, min(100, int(match.group(1))))

    context = {
        'current_skills_item': current_skills_item,
        'missing_skills_item': missing_skills_item,
        'recommended_skills_item': recommended_skills_item,
        'career_readiness_item': career_readiness_item,
        'career_readiness_pct': career_readiness_pct,
        'next_steps_item': next_steps_item,
        'top_skills': top_skills,
        'resources_snapshot': resources_snapshot,
        'batches': batches,
        'batches_page': batches_page,
        'query': query,
        'category_filter': category_filter,
        'selected_batch_id': selected_batch_id,
        'has_analysis': any([
            current_skills_item,
            missing_skills_item,
            recommended_skills_item,
            career_readiness_item,
            next_steps_item,
        ]),
    }
    return render(request, 'recommendations.html', context)


@login_required
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile_obj)
        if form.is_valid():
            form.save()
            if not SkillAssessment.objects.filter(user=request.user).exists():
                messages.success(request, 'Profile updated! Now complete your first skill assessment.')
                return redirect('assessment')
            messages.success(request, 'Profile updated successfully!')
            return redirect('dashboard')
    else:
        form = ProfileForm(instance=profile_obj)

    return render(request, 'profile.html', {'form': form})


@login_required
def learning_roadmap(request):
    """Generate and display a persisted week-by-week learning roadmap."""
    latest_assessment = SkillAssessment.objects.filter(user=request.user).order_by('-created_at').first()
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        prepared, err_redirect = _prepare_ai_generation(request, 'roadmap')
        if err_redirect:
            return err_redirect
        client, profile_obj, latest_assessment, all_assessments, resources = prepared

        try:
            roadmap = generate_roadmap_batch(
                client, request.user, profile_obj, latest_assessment, all_assessments, resources
            )
            record_ai_rate_limit(request.user, action='ai_generate')
            messages.success(request, f'Generated and saved your {roadmap.weeks.count()}-week learning roadmap!')
            return redirect(f"{reverse('roadmap')}?roadmap={roadmap.id}")
        except Exception as exc:
            _handle_groq_error(request, exc, 'generate roadmap')
            return redirect('roadmap')

    roadmap_history = list(LearningRoadmap.objects.filter(user=request.user).order_by('-created_at'))
    roadmap_paginator = Paginator(roadmap_history, 5)
    roadmap_page = roadmap_paginator.get_page(request.GET.get('page'))

    selected_id = request.GET.get('roadmap')
    if selected_id and str(selected_id).isdigit():
        roadmap = LearningRoadmap.objects.filter(user=request.user, pk=int(selected_id)).prefetch_related('weeks').first()
    else:
        roadmap = LearningRoadmap.objects.filter(user=request.user).prefetch_related('weeks').first()

    weeks = list(roadmap.weeks.all()) if roadmap else []
    context = {
        'latest_assessment': latest_assessment,
        'profile': profile_obj,
        'roadmap': roadmap,
        'weeks': weeks,
        'roadmap_history': roadmap_history,
        'roadmap_page': roadmap_page,
        'completion_percentage': roadmap.completion_percentage if roadmap else 0,
        'has_roadmap': roadmap is not None and len(weeks) > 0,
    }
    return render(request, 'learning_roadmap.html', context)


@login_required
@require_POST
def delete_recommendation_batch(request, batch_id):
    """Delete a recommendation batch owned by the logged-in user."""
    qs = Recommendation.objects.filter(user=request.user, batch_id=batch_id)
    if not qs.exists():
        get_object_or_404(Recommendation, user=request.user, batch_id=batch_id)
    qs.delete()
    messages.success(request, 'Recommendation batch deleted.')
    return redirect('recommendations')


@login_required
@require_POST
def delete_roadmap(request, roadmap_id):
    """Delete a learning roadmap owned by the logged-in user."""
    roadmap = get_object_or_404(LearningRoadmap, pk=roadmap_id, user=request.user)
    roadmap.delete()
    messages.success(request, 'Learning roadmap deleted.')
    return redirect('roadmap')


@login_required
@require_POST
def toggle_roadmap_week(request, week_id):
    """Toggle completion status for a user's own RoadmapWeek."""
    week = get_object_or_404(RoadmapWeek, pk=week_id, roadmap__user=request.user)
    week.is_completed = not week.is_completed
    week.completed_at = timezone.now() if week.is_completed else None
    week.save(update_fields=['is_completed', 'completed_at'])
    status_label = 'completed' if week.is_completed else 'in progress'
    messages.success(request, f'Week {week.week_number} marked as {status_label}.')
    return redirect(f"{reverse('roadmap')}?roadmap={week.roadmap_id}")


@login_required
def career_guidance(request):
    """Generate and display AI career guidance with job roles, growth paths, and SDG 4/5/8 links."""
    latest_assessment = SkillAssessment.objects.filter(user=request.user).order_by('-created_at').first()

    if request.method == 'POST':
        prepared, err_redirect = _prepare_ai_generation(request, 'career_guidance')
        if err_redirect:
            return err_redirect
        client, profile_obj, latest_assessment, all_assessments, resources = prepared

        try:
            guidance = generate_career_guidance_batch(
                client, request.user, profile_obj, latest_assessment, all_assessments, resources
            )
            record_ai_rate_limit(request.user, action='ai_generate')
            messages.success(request, 'Generated personalized AI career guidance.')
            return redirect(f"{reverse('career_guidance')}?guidance={guidance.id}")
        except Exception as exc:
            _handle_groq_error(request, exc, 'generate career guidance')
            return redirect('career_guidance')

    guidance_history = list(CareerGuidance.objects.filter(user=request.user).order_by('-created_at'))
    selected_id = request.GET.get('guidance')
    if selected_id and str(selected_id).isdigit():
        guidance = CareerGuidance.objects.filter(user=request.user, pk=int(selected_id)).first()
    else:
        guidance = guidance_history[0] if guidance_history else None

    context = {
        'latest_assessment': latest_assessment,
        'guidance': guidance,
        'guidance_history': guidance_history,
        'has_guidance': guidance is not None,
    }
    return render(request, 'career_guidance.html', context)


def _is_safe_http_url(url):
    return isinstance(url, str) and (url.startswith('https://') or url.startswith('http://'))


@login_required
def resources_view(request):
    """Browse retrieved YouTube, Wikipedia, and NSDC/Skill India resources with search, filter, and pagination."""
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    latest_assessment = SkillAssessment.objects.filter(user=request.user).order_by('-created_at').first()

    query = (request.GET.get('q') or '').strip()
    source_filter = (request.GET.get('source') or 'all').strip().lower()

    retrieved = retrieve_learning_resources(
        skill_name=query or (latest_assessment.skill_name if latest_assessment else ''),
        career_goal=profile_obj.career_goal,
        interests=profile_obj.interests,
        max_youtube=6,
    )

    items = []
    seen_urls = set()

    for yt in retrieved.get('youtube', []):
        url = yt.get('link', '')
        if url and url not in seen_urls:
            seen_urls.add(url)
            items.append({
                'source': 'youtube',
                'source_label': 'YouTube',
                'title': yt.get('title', ''),
                'subtitle': yt.get('channel', ''),
                'description': '',
                'thumbnail': yt.get('thumbnail', ''),
                'url': url,
                'last_verified': '',
            })

    for wiki in retrieved.get('wikipedia', []):
        url = wiki.get('link', '')
        if url and url not in seen_urls:
            seen_urls.add(url)
            items.append({
                'source': 'wikipedia',
                'source_label': 'Wikipedia',
                'title': wiki.get('title', ''),
                'subtitle': 'Encyclopedia Summary',
                'description': wiki.get('summary', ''),
                'thumbnail': '',
                'url': url,
                'last_verified': '',
            })

    for nsdc in SkillIndiaResource.objects.filter(is_active=True).order_by('title'):
        if nsdc.official_url not in seen_urls:
            seen_urls.add(nsdc.official_url)
            items.append({
                'source': 'nsdc',
                'source_label': 'NSDC / Skill India',
                'title': nsdc.title,
                'subtitle': nsdc.organization,
                'description': nsdc.description,
                'thumbnail': '',
                'url': nsdc.official_url,
                'last_verified': nsdc.last_verified.isoformat(),
            })

    if query:
        q_lower = query.lower()
        items = [
            it for it in items
            if q_lower in it['title'].lower()
            or q_lower in it['subtitle'].lower()
            or q_lower in it['description'].lower()
        ]
    if source_filter in {'youtube', 'wikipedia', 'nsdc'}:
        items = [it for it in items if it['source'] == source_filter]

    bookmarked_urls = set(Bookmark.objects.filter(user=request.user).values_list('url', flat=True))
    watched_urls = set(WatchedVideo.objects.filter(user=request.user).values_list('url', flat=True))
    for it in items:
        it['is_bookmarked'] = it['url'] in bookmarked_urls
        it['is_watched'] = it['url'] in watched_urls

    paginator = Paginator(items, 9)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'resources.html', {
        'page_obj': page_obj,
        'query': query,
        'source_filter': source_filter,
        'total_count': paginator.count,
    })


@login_required
def bookmarks_view(request):
    """Display, search, filter, and paginate user bookmarks and watched videos."""
    query = (request.GET.get('q') or '').strip()
    source_filter = (request.GET.get('source') or 'all').strip().lower()

    bookmarks_qs = Bookmark.objects.filter(user=request.user)
    if query:
        bookmarks_qs = bookmarks_qs.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if source_filter in {'youtube', 'wikipedia', 'nsdc', 'other'}:
        bookmarks_qs = bookmarks_qs.filter(source=source_filter)

    paginator = Paginator(bookmarks_qs, 9)
    page_obj = paginator.get_page(request.GET.get('page'))

    watched_qs = WatchedVideo.objects.filter(user=request.user)
    if query:
        watched_qs = watched_qs.filter(Q(title__icontains=query) | Q(channel__icontains=query))

    return render(request, 'bookmarks.html', {
        'page_obj': page_obj,
        'watched_videos': watched_qs[:12],
        'query': query,
        'source_filter': source_filter,
        'total_bookmarks': paginator.count,
    })


@login_required
@require_POST
def toggle_bookmark(request):
    """Add or remove a resource bookmark owned by the logged-in user."""
    url = (request.POST.get('url') or '').strip()
    if not _is_safe_http_url(url):
        messages.error(request, 'Invalid resource URL.')
        return redirect(request.POST.get('next') or 'resources')

    existing = Bookmark.objects.filter(user=request.user, url=url).first()
    if existing:
        existing.delete()
        messages.success(request, 'Removed from bookmarks.')
    else:
        source = (request.POST.get('source') or 'other').strip().lower()
        if source not in {'youtube', 'wikipedia', 'nsdc', 'other'}:
            source = 'other'
        Bookmark.objects.create(
            user=request.user,
            title=(request.POST.get('title') or 'Saved Resource')[:255],
            url=url[:500],
            source=source,
            description=(request.POST.get('description') or '')[:1000],
            thumbnail=(request.POST.get('thumbnail') or '')[:500],
        )
        messages.success(request, 'Saved to bookmarks.')

    next_url = request.POST.get('next') or ''
    if next_url.startswith('/'):
        return redirect(next_url)
    return redirect('resources')


def rate_limited_admin_login(request):
    """Apply shared rate limiting to /admin/login/ POST attempts before delegating to Django admin."""
    from django.contrib import admin

    if request.method == 'POST':
        allowed, retry_after = check_shared_rate_limit(request, 'login', max_attempts=10, window_seconds=300)
        if not allowed:
            return render(
                request,
                '403.html',
                {'rate_limit_message': f'Too many login attempts. Please try again in {retry_after} seconds.'},
                status=429,
            )
    return admin.site.login(request)


class HerAscendLoginView(LoginView):
    """Login view protected by a shared cross-worker rate limit."""

    template_name = 'login.html'
    form_class = BootstrapAuthenticationForm

    def post(self, request, *args, **kwargs):
        allowed, retry_after = check_shared_rate_limit(request, 'login', max_attempts=10, window_seconds=300)
        if not allowed:
            messages.error(request, f'Too many login attempts. Please try again in {retry_after} seconds.')
            return render(request, self.template_name, {'form': self.get_form()}, status=429)
        return super().post(request, *args, **kwargs)


class HerAscendPasswordResetView(PasswordResetView):
    """Password reset view that reports when email delivery is unavailable."""

    form_class = HerAscendPasswordResetForm
    template_name = 'password_reset_form.html'
    email_template_name = 'registration/password_reset_email.html'
    subject_template_name = 'registration/password_reset_subject.txt'

    def _email_available(self):
        return bool(getattr(settings, 'EMAIL_VERIFICATION_REQUIRED', True) and is_email_configured())

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['email_available'] = self._email_available()
        return ctx

    def post(self, request, *args, **kwargs):
        allowed, retry_after = check_shared_rate_limit(request, 'password_reset', max_attempts=5, window_seconds=600)
        if not allowed:
            messages.error(request, f'Too many password reset requests. Please try again in {retry_after} seconds.')
            return render(
                request,
                self.template_name,
                {'form': self.get_form(), 'email_available': self._email_available()},
                status=429,
            )
        if not self._email_available():
            messages.error(request, 'Password reset via email is currently unavailable.')
            return render(request, self.template_name, {'form': self.get_form(), 'email_available': False})
        try:
            return super().post(request, *args, **kwargs)
        except Exception as exc:
            logger.error('Password reset email failed: %s', type(exc).__name__)
            messages.error(request, 'Unable to send password reset email right now. Please try again later.')
            return render(request, self.template_name, {'form': self.get_form(), 'email_available': True})


@login_required
def settings_view(request):
    """Account settings page with profile/password links and account deletion."""
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    delete_form = DeleteAccountForm()
    return render(request, 'settings.html', {
        'profile': profile_obj,
        'delete_form': delete_form,
    })


@login_required
@require_POST
def delete_account(request):
    """Verify password and permanently delete the logged-in user's account."""
    form = DeleteAccountForm(request.POST)
    if not form.is_valid() or not request.user.check_password(form.cleaned_data['password']):
        messages.error(request, 'Incorrect password. Your account was not deleted.')
        return redirect('settings')

    user = request.user
    logout(request)
    user.delete()
    messages.success(request, 'Your account and associated data have been permanently deleted.')
    return redirect('home')


def privacy_view(request):
    """Public privacy and AI data handling policy page."""
    return render(request, 'privacy.html')


@login_required
@require_POST
def toggle_watched_video(request):
    """Mark or unmark a YouTube video as watched for the logged-in user."""
    url = (request.POST.get('url') or '').strip()
    if not _is_safe_http_url(url):
        messages.error(request, 'Invalid video URL.')
        return redirect(request.POST.get('next') or 'resources')

    existing = WatchedVideo.objects.filter(user=request.user, url=url).first()
    if existing:
        existing.delete()
        messages.success(request, 'Removed from watched videos.')
    else:
        WatchedVideo.objects.create(
            user=request.user,
            title=(request.POST.get('title') or 'YouTube Video')[:255],
            url=url[:500],
            channel=(request.POST.get('channel') or '')[:150],
            thumbnail=(request.POST.get('thumbnail') or '')[:500],
        )
        messages.success(request, 'Marked video as watched.')

    next_url = request.POST.get('next') or ''
    if next_url.startswith('/'):
        return redirect(next_url)
    return redirect('resources')


def rate_limited_admin_login(request):
    """Apply shared rate limiting to /admin/login/ POST attempts before delegating to Django admin."""
    from django.contrib import admin

    if request.method == 'POST':
        allowed, retry_after = check_shared_rate_limit(request, 'login', max_attempts=10, window_seconds=300)
        if not allowed:
            return render(
                request,
                '403.html',
                {'rate_limit_message': f'Too many login attempts. Please try again in {retry_after} seconds.'},
                status=429,
            )
    return admin.site.login(request)


class HerAscendLoginView(LoginView):
    """Login view protected by a shared cross-worker rate limit."""

    template_name = 'login.html'
    form_class = BootstrapAuthenticationForm

    def post(self, request, *args, **kwargs):
        allowed, retry_after = check_shared_rate_limit(request, 'login', max_attempts=10, window_seconds=300)
        if not allowed:
            messages.error(request, f'Too many login attempts. Please try again in {retry_after} seconds.')
            return render(request, self.template_name, {'form': self.get_form()}, status=429)
        return super().post(request, *args, **kwargs)


class HerAscendPasswordResetView(PasswordResetView):
    """Password reset view that reports when email delivery is unavailable."""

    form_class = HerAscendPasswordResetForm
    template_name = 'password_reset_form.html'
    email_template_name = 'registration/password_reset_email.html'
    subject_template_name = 'registration/password_reset_subject.txt'

    def _email_available(self):
        return bool(getattr(settings, 'EMAIL_VERIFICATION_REQUIRED', True) and is_email_configured())

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['email_available'] = self._email_available()
        return ctx

    def post(self, request, *args, **kwargs):
        allowed, retry_after = check_shared_rate_limit(request, 'password_reset', max_attempts=5, window_seconds=600)
        if not allowed:
            messages.error(request, f'Too many password reset requests. Please try again in {retry_after} seconds.')
            return render(
                request,
                self.template_name,
                {'form': self.get_form(), 'email_available': self._email_available()},
                status=429,
            )
        if not self._email_available():
            messages.error(request, 'Password reset via email is currently unavailable.')
            return render(request, self.template_name, {'form': self.get_form(), 'email_available': False})
        try:
            return super().post(request, *args, **kwargs)
        except Exception as exc:
            logger.error('Password reset email failed: %s', type(exc).__name__)
            messages.error(request, 'Unable to send password reset email right now. Please try again later.')
            return render(request, self.template_name, {'form': self.get_form(), 'email_available': True})


@login_required
def settings_view(request):
    """Account settings page with profile/password links and account deletion."""
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    delete_form = DeleteAccountForm()
    return render(request, 'settings.html', {
        'profile': profile_obj,
        'delete_form': delete_form,
    })


@login_required
@require_POST
def delete_account(request):
    """Verify password and permanently delete the logged-in user's account."""
    form = DeleteAccountForm(request.POST)
    if not form.is_valid() or not request.user.check_password(form.cleaned_data['password']):
        messages.error(request, 'Incorrect password. Your account was not deleted.')
        return redirect('settings')

    user = request.user
    logout(request)
    user.delete()
    messages.success(request, 'Your account and associated data have been permanently deleted.')
    return redirect('home')


def privacy_view(request):
    """Public privacy and AI data handling policy page."""
    return render(request, 'privacy.html')
