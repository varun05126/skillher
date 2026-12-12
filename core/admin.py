from django.contrib import admin
from .models import (
    AIRateLimit,
    Bookmark,
    CareerGuidance,
    LearningRoadmap,
    Profile,
    Recommendation,
    RequestRateLimit,
    ResourceCache,
    RoadmapWeek,
    SkillAssessment,
    SkillIndiaResource,
    WatchedVideo,
)

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'education', 'experience_level', 'career_goal', 'email_verified')
    list_filter = ('experience_level', 'email_verified')
    search_fields = ('user__username', 'user__email', 'education', 'interests', 'bio', 'career_goal')


@admin.register(SkillAssessment)
class SkillAssessmentAdmin(admin.ModelAdmin):
    list_display = ('user', 'skill_name', 'self_rated_level', 'years_of_experience', 'confidence_level', 'frequency_use', 'formal_training', 'created_at')
    list_filter = ('self_rated_level', 'years_of_experience', 'confidence_level', 'frequency_use', 'formal_training', 'created_at')
    search_fields = ('user__username', 'skill_name', 'primary_goal')
    readonly_fields = ('created_at',)


@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ('user', 'batch_id', 'title', 'source', 'created_at')
    list_filter = ('source', 'created_at')
    search_fields = ('user__username', 'title', 'description', 'batch_id')
    readonly_fields = ('created_at',)


@admin.register(LearningRoadmap)
class LearningRoadmapAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'batch_id', 'total_duration', 'created_at')
    search_fields = ('user__username', 'title', 'final_goal')
    readonly_fields = ('created_at',)


@admin.register(RoadmapWeek)
class RoadmapWeekAdmin(admin.ModelAdmin):
    list_display = ('roadmap', 'week_number', 'title', 'is_completed', 'completed_at')
    list_filter = ('is_completed',)
    search_fields = ('title', 'description')


@admin.register(CareerGuidance)
class CareerGuidanceAdmin(admin.ModelAdmin):
    list_display = ('user', 'batch_id', 'created_at')
    search_fields = ('user__username', 'summary')
    readonly_fields = ('created_at',)


@admin.register(AIRateLimit)
class AIRateLimitAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'last_requested_at')
    list_filter = ('action',)


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'source', 'created_at')
    list_filter = ('source', 'created_at')
    search_fields = ('user__username', 'title', 'url')
    readonly_fields = ('created_at',)


@admin.register(WatchedVideo)
class WatchedVideoAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'channel', 'watched_at')
    list_filter = ('watched_at',)
    search_fields = ('user__username', 'title', 'channel', 'url')
    readonly_fields = ('watched_at',)


@admin.register(RequestRateLimit)
class RequestRateLimitAdmin(admin.ModelAdmin):
    list_display = ('key', 'attempts', 'window_started_at', 'updated_at')
    search_fields = ('key',)
    readonly_fields = ('updated_at',)


@admin.register(ResourceCache)
class ResourceCacheAdmin(admin.ModelAdmin):
    list_display = ('source', 'query_key', 'expires_at', 'updated_at')
    list_filter = ('source',)
    search_fields = ('query_key',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(SkillIndiaResource)
class SkillIndiaResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'organization', 'resource_type', 'last_verified', 'is_active')
    list_filter = ('resource_type', 'is_active', 'last_verified')
    search_fields = ('title', 'organization', 'category', 'description', 'official_url')
    readonly_fields = ('created_at', 'updated_at')
