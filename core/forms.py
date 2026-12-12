import re

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.template import loader

from .email_backend import is_email_configured
from .models import Profile, SkillAssessment


def _clean_safe_text(value, field_label, min_len=0, max_len=None, required=False):
    """Strip text and enforce length and basic HTML-tag safety checks."""
    text = (value or '').strip()
    if not text:
        if required:
            raise ValidationError(f'{field_label} is required.')
        return ''
    if '<' in text or '>' in text:
        raise ValidationError(f'{field_label} cannot contain angle brackets (< or >).')
    if min_len and len(text) < min_len:
        raise ValidationError(f'{field_label} must be at least {min_len} characters long.')
    if max_len and len(text) > max_len:
        raise ValidationError(f'{field_label} must be at most {max_len} characters long.')
    return text


class BootstrapAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label='Username or Email',
        widget=forms.TextInput(attrs={
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Username or Email'
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Password'
        })
    )

    def clean(self):
        raw_identifier = (self.cleaned_data.get('username') or '').strip()
        if '@' in raw_identifier:
            matches = User.objects.filter(email__iexact=raw_identifier)
            if matches.count() == 1:
                self.cleaned_data['username'] = matches.first().username
        return super().clean()

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not getattr(settings, 'EMAIL_VERIFICATION_REQUIRED', True) or not is_email_configured():
            return
        try:
            profile = user.profile
        except Profile.DoesNotExist:
            return
        if not profile.email_verified:
            raise ValidationError(
                'Please verify your email address before logging in. Check your inbox or request a new verification link.',
                code='email_not_verified',
            )


class BootstrapUserCreationForm(UserCreationForm):
    full_name = forms.CharField(
        label='Full Name',
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Full Name'
        })
    )
    email = forms.EmailField(
        label='Email',
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Email'
        })
    )

    class Meta(UserCreationForm.Meta):
        fields = ('full_name', 'username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Username'
        })
        self.fields['password1'].widget.attrs.update({
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Password'
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'input-glass block w-full mt-1',
            'placeholder': 'Confirm Password'
        })

    def clean_full_name(self):
        name = _clean_safe_text(self.cleaned_data.get('full_name'), 'Full Name', min_len=2, max_len=100, required=True)
        if not re.search(r'[A-Za-z]', name):
            raise ValidationError('Full Name must contain at least one letter.')
        return name

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email:
            raise ValidationError('Email is required.')
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['full_name']
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            require_verify = getattr(settings, 'EMAIL_VERIFICATION_REQUIRED', True) and is_email_configured()
            Profile.objects.update_or_create(
                user=user,
                defaults={'email_verified': not require_verify},
            )
        return user


class DeleteAccountForm(forms.Form):
    password = forms.CharField(
        label='Confirm Password',
        widget=forms.PasswordInput(attrs={
            'class': 'input w-full px-4 py-2',
            'placeholder': 'Enter your current password to confirm'
        })
    )


class HerAscendPasswordResetForm(PasswordResetForm):
    """PasswordResetForm that propagates delivery errors so UI never falsely claims email was sent."""

    def send_mail(
        self,
        subject_template_name,
        email_template_name,
        context,
        from_email,
        to_email,
        html_email_template_name=None,
    ):
        subject = loader.render_to_string(subject_template_name, context)
        subject = ''.join(subject.splitlines())
        body = loader.render_to_string(email_template_name, context)
        email_message = EmailMultiAlternatives(subject, body, from_email, [to_email])
        if html_email_template_name is not None:
            html_email = loader.render_to_string(html_email_template_name, context)
            email_message.attach_alternative(html_email, 'text/html')
        email_message.send()


class ResendVerificationForm(forms.Form):
    email = forms.EmailField(
        label='Email Address',
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'input w-full px-4 py-2',
            'placeholder': 'Enter your registered email'
        })
    )

    def clean_email(self):
        return (self.cleaned_data.get('email') or '').strip().lower()


class SkillAssessmentForm(forms.ModelForm):
    class Meta:
        model = SkillAssessment
        fields = [
            'skill_name',
            'self_rated_level',
            'years_of_experience',
            'confidence_level',
            'frequency_use',
            'formal_training',
            'primary_goal',
            'proficiency',
        ]
        widgets = {
            'skill_name': forms.TextInput(attrs={
                'class': 'input-glass block w-full mt-1',
                'placeholder': 'Enter skill name (e.g., Python, Communication)'
            }),
            'self_rated_level': forms.Select(attrs={
                'class': 'input-glass block w-full mt-1'
            }),
            'years_of_experience': forms.Select(attrs={
                'class': 'input-glass block w-full mt-1'
            }),
            'confidence_level': forms.Select(attrs={
                'class': 'input-glass block w-full mt-1'
            }),
            'frequency_use': forms.Select(attrs={
                'class': 'input-glass block w-full mt-1'
            }),
            'formal_training': forms.CheckboxInput(attrs={
                'class': 'mt-1'
            }),
            'primary_goal': forms.TextInput(attrs={
                'class': 'input-glass block w-full mt-1',
                'placeholder': "What's your primary goal for improving this skill?"
            }),
            'proficiency': forms.NumberInput(attrs={
                'class': 'input-glass block w-full mt-1',
                'min': 0,
                'max': 100,
                'placeholder': 'Proficiency percentage (0-100)'
            }),
        }

    def clean_skill_name(self):
        skill = _clean_safe_text(self.cleaned_data.get('skill_name'), 'Skill name', min_len=2, max_len=100, required=True)
        if not re.search(r'[A-Za-z0-9]', skill):
            raise ValidationError('Skill name must contain letters or numbers.')
        return skill

    def clean_primary_goal(self):
        return _clean_safe_text(self.cleaned_data.get('primary_goal'), 'Primary goal', max_len=200, required=False)


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['education', 'interests', 'career_goal', 'experience_level', 'bio']
        widgets = {
            'education': forms.TextInput(attrs={
                'class': 'input w-full px-4 py-2 mb-2',
                'placeholder': "e.g., Bachelor's in Computer Science, High School, Bootcamp",
                'list': 'education-suggestions',
            }),
            'interests': forms.Textarea(attrs={
                'class': 'textarea w-full px-4 py-2 mb-2',
                'rows': 3,
                'placeholder': 'e.g., Web Development, Data Analytics, UI/UX Design, Leadership'
            }),
            'bio': forms.Textarea(attrs={
                'class': 'glass w-full px-4 py-2 mb-2 focus:ring-2 focus:ring-indigo-500 focus-ring-opacity-50',
                'rows': 4,
                'placeholder': 'Tell us about yourself...'
            }),
            'career_goal': forms.TextInput(attrs={
                'class': 'glass w-full px-4 py-2 mb-2 focus:ring-2 focus:ring-indigo-500 focus-ring-opacity-50',
                'placeholder': 'Your career goal',
                'list': 'career-goal-suggestions'
            }),
            'experience_level': forms.Select(attrs={
                'class': 'glass w-full px-4 py-2 mb-2 focus:ring-2 focus:ring-indigo-500 focus-ring-opacity-50'
            }),
        }

    def clean_education(self):
        return _clean_safe_text(self.cleaned_data.get('education'), 'Education', min_len=2, max_len=150, required=True)

    def clean_interests(self):
        return _clean_safe_text(self.cleaned_data.get('interests'), 'Interests', min_len=3, max_len=500, required=True)

    def clean_career_goal(self):
        return _clean_safe_text(self.cleaned_data.get('career_goal'), 'Career goal', min_len=2, max_len=200, required=True)

    def clean_experience_level(self):
        level = (self.cleaned_data.get('experience_level') or '').strip()
        if not level:
            raise ValidationError('Experience level is required.')
        return level

    def clean_bio(self):
        return _clean_safe_text(self.cleaned_data.get('bio'), 'Bio', max_len=1000, required=False)
