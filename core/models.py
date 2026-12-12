from django.contrib.auth.models import User
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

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

    def __str__(self):
        return f"{self.user.username} - {self.skill_name} ({self.self_rated_level})"

class Recommendation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    SOURCE_CHOICES = [
        ('groq_ai', 'Groq AI'),
        ('groq_analysis', 'Groq Analysis'),
    ]
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='groq_ai')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.title}"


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