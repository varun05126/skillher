import uuid

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    bio = models.TextField(blank=True)
    education = models.CharField(max_length=150, blank=True)
    interests = models.TextField(blank=True)
    career_goal = models.CharField(max_length=200, blank=True)
    EXPERIENCE_LEVELS = [
        ('beginner', 'Beginner'),
        ('intermediate', 'Intermediate'),
        ('advanced', 'Advanced'),
    ]
    experience_level = models.CharField(max_length=20, choices=EXPERIENCE_LEVELS, blank=True)
    email_verified = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username}'s profile"

class SkillAssessment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    skill_name = models.CharField(max_length=100)
    SELF_RATED_LEVELS = [
        ('beginner', 'Beginner'),
        ('intermediate', 'Intermediate'),
        ('advanced', 'Advanced'),
    ]
    self_rated_level = models.CharField(max_length=20, choices=SELF_RATED_LEVELS)
    # New fields for richer assessment
    YEARS_OF_EXPERIENCE_CHOICES = [
        (0, 'Less than 1 year'),
        (1, '1-2 years'),
        (2, '3-5 years'),
        (3, '6-10 years'),
        (4, 'More than 10 years'),
    ]
    years_of_experience = models.IntegerField(choices=YEARS_OF_EXPERIENCE_CHOICES, blank=True, null=True)
    CONFIDENCE_LEVEL_CHOICES = [
        (1, '1 - Not confident'),
        (2, '2 - Slightly confident'),
        (3, '3 - Moderately confident'),
        (4, '4 - Very confident'),
        (5, '5 - Extremely confident'),
    ]
    confidence_level = models.IntegerField(choices=CONFIDENCE_LEVEL_CHOICES, blank=True, null=True)
    FREQUENCY_CHOICES = [
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('rarely', 'Rarely'),
    ]
    frequency_use = models.CharField(max_length=10, choices=FREQUENCY_CHOICES, blank=True)
    formal_training = models.BooleanField(default=False)
    primary_goal = models.CharField(max_length=200, blank=True)
    # New field for skill progress tracking (0-100%)
    proficiency = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Proficiency percentage (0-100)",
        verbose_name="Proficiency Level (%)"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.skill_name} ({self.self_rated_level})"

class Recommendation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    batch_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    title = models.CharField(max_length=200)
    description = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    SOURCE_CHOICES = [
        ('groq_ai', 'Groq AI'),
        ('groq_analysis', 'Groq Analysis'),
    ]
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='groq_ai')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['user', 'batch_id']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.title}"


class LearningRoadmap(models.Model):
    """Persisted week-by-week learning roadmap generated for a user."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='roadmaps')
    batch_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    title = models.CharField(max_length=255)
    final_goal = models.CharField(max_length=255, blank=True)
    total_duration = models.CharField(max_length=100, blank=True)
    resources_snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.title}"

    @property
    def completion_percentage(self):
        weeks = list(self.weeks.all())
        if not weeks:
            return 0
        completed = sum(1 for w in weeks if w.is_completed)
        return int(round((completed / len(weeks)) * 100))


class RoadmapWeek(models.Model):
    """Individual week item inside a LearningRoadmap with completion tracking."""

    roadmap = models.ForeignKey(LearningRoadmap, on_delete=models.CASCADE, related_name='weeks')
    week_number = models.PositiveIntegerField()
    title = models.CharField(max_length=255)
    description = models.TextField()
    estimated_time = models.CharField(max_length=100, blank=True)
    resources = models.JSONField(default=list, blank=True)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['week_number']
        unique_together = ('roadmap', 'week_number')

    def __str__(self):
        return f"Week {self.week_number}: {self.title}"


class CareerGuidance(models.Model):
    """Persisted AI career guidance with job roles, growth paths, and SDG alignment."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='career_guidances')
    batch_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    summary = models.TextField(blank=True)
    job_roles = models.JSONField(default=list, blank=True)
    growth_paths = models.JSONField(default=list, blank=True)
    sdg_alignment = models.JSONField(default=list, blank=True)
    resources_snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.username} - Career Guidance ({self.created_at:%Y-%m-%d})"


class AIRateLimit(models.Model):
    """Cross-worker database rate limit tracker for AI generation."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_rate_limits')
    action = models.CharField(max_length=50, default='ai_generate')
    last_requested_at = models.DateTimeField()

    class Meta:
        unique_together = ('user', 'action')

    def __str__(self):
        return f"{self.user.username} - {self.action}"


class Bookmark(models.Model):
    """User-saved learning resource bookmark."""

    SOURCE_CHOICES = [
        ('youtube', 'YouTube'),
        ('wikipedia', 'Wikipedia'),
        ('nsdc', 'NSDC / Skill India'),
        ('other', 'Other'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookmarks')
    title = models.CharField(max_length=255)
    url = models.URLField(max_length=500)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='other')
    description = models.TextField(blank=True)
    thumbnail = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'url')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.title}"


class WatchedVideo(models.Model):
    """Tracks YouTube videos marked as watched by a user."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='watched_videos')
    title = models.CharField(max_length=255)
    url = models.URLField(max_length=500)
    channel = models.CharField(max_length=150, blank=True)
    thumbnail = models.URLField(max_length=500, blank=True)
    watched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'url')
        ordering = ['-watched_at']
        indexes = [
            models.Index(fields=['user', '-watched_at']),
        ]

    def __str__(self):
        return f"{self.user.username} watched {self.title}"


class RequestRateLimit(models.Model):
    """Shared cross-worker rate limit state for auth endpoints (login, register, resend, reset)."""

    key = models.CharField(max_length=128, unique=True)
    attempts = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField()
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.key} ({self.attempts})"


class ResourceCache(models.Model):
    """Database cache for public YouTube and Wikipedia query results."""

    SOURCE_CHOICES = [
        ('youtube', 'YouTube'),
        ('wikipedia', 'Wikipedia'),
    ]

    source = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    query_key = models.CharField(max_length=255)
    payload = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        unique_together = ('source', 'query_key')
        indexes = [
            models.Index(fields=['source', 'query_key']),
        ]

    def __str__(self):
        return f"{self.source}: {self.query_key}"


class SkillIndiaResource(models.Model):
    """Admin-managed official NSDC / Skill India / Government of India learning resources."""

    RESOURCE_TYPES = [
        ('portal', 'Official Portal'),
        ('scheme', 'Government Scheme'),
        ('course', 'Course Platform'),
    ]

    title = models.CharField(max_length=200)
    organization = models.CharField(max_length=150, default='NSDC / Skill India')
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPES, default='scheme')
    category = models.CharField(
        max_length=200,
        blank=True,
        help_text='Comma-separated skill/topic keywords for matching (e.g. python, data, digital, entrepreneurship)',
    )
    description = models.TextField()
    official_url = models.URLField(unique=True)
    last_verified = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return f"{self.title} ({self.organization})"