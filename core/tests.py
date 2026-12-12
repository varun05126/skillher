from datetime import date, timedelta
import json
import os
import subprocess
import sys
from unittest.mock import MagicMock, patch

import httpx
from django.conf import settings
from django.contrib.auth.models import AnonymousUser, User
from django.core import mail
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (
    AIRateLimit,
    Bookmark,
    CareerGuidance,
    LearningRoadmap,
    Profile,
    Recommendation,
    ResourceCache,
    RoadmapWeek,
    SkillAssessment,
    SkillIndiaResource,
    WatchedVideo,
)
from .services.ai_analysis import build_ai_context, filter_allowed_links
from .services.resources import (
    WIKIPEDIA_USER_AGENT,
    build_search_terms,
    fetch_skill_india_resources,
    fetch_wikipedia_summary,
    fetch_youtube_resources,
    retrieve_learning_resources,
)


@override_settings(SECURE_SSL_REDIRECT=False)
class Phase2RegressionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testlearner', password='StrongPass123!')
        self.profile = Profile.objects.create(
            user=self.user,
            bio='Aspiring developer',
            career_goal='Software Engineer',
            experience_level='beginner',
        )
        self.assessment = SkillAssessment.objects.create(
            user=self.user,
            skill_name='Python',
            self_rated_level='beginner',
            proficiency=45,
            formal_training=True,
        )

    def test_login_url_redirects_to_login_not_accounts_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard')}")

    def test_production_requires_secret_key_and_database_url(self):
        env_no_secret = os.environ.copy()
        env_no_secret['DEBUG'] = 'False'
        env_no_secret['SECRET_KEY'] = ''
        env_no_secret['DATABASE_URL'] = 'postgres://user:pass@localhost:5432/db'
        res = subprocess.run(
            [sys.executable, '-c', 'import herascend.settings'],
            env=env_no_secret,
            capture_output=True,
            text=True,
            cwd=settings.BASE_DIR,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn('SECRET_KEY', res.stderr)

        env_no_db = os.environ.copy()
        env_no_db['DEBUG'] = 'False'
        env_no_db['SECRET_KEY'] = 'prod-secret-key-at-least-50-characters-long-for-testing-12345'
        env_no_db['DATABASE_URL'] = ''
        res2 = subprocess.run(
            [sys.executable, '-c', 'import herascend.settings'],
            env=env_no_db,
            capture_output=True,
            text=True,
            cwd=settings.BASE_DIR,
        )
        self.assertNotEqual(res2.returncode, 0)
        self.assertIn('DATABASE_URL', res2.stderr)

    def test_django_system_check_passes_cleanly(self):
        call_command('check')

    def test_500_template_has_dark_mode_css(self):
        html = render_to_string('500.html')
        self.assertIn('[data-theme="dark"]', html)
        self.assertIn('id="theme-toggle"', html)
        self.assertIn('.button-primary', html)

    def test_404_and_403_templates_render_with_safe_home_links(self):
        html_404_anon = render_to_string('404.html', {'user': AnonymousUser()})
        self.assertIn('href="/"', html_404_anon)
        html_403 = render_to_string('403.html', {'user': AnonymousUser()})
        self.assertIn('403', html_403)
        self.assertIn('href="/"', html_403)

    def test_logout_requires_post_and_navbar_uses_post_form(self):
        self.client.force_login(self.user)
        dash = self.client.get(reverse('dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, reverse('roadmap'))
        self.assertContains(dash, f'action="{reverse("logout")}"')
        self.assertNotContains(dash, 'href="#"')

        get_logout = self.client.get(reverse('logout'))
        self.assertEqual(get_logout.status_code, 405)

        post_logout = self.client.post(reverse('logout'))
        self.assertRedirects(post_logout, reverse('login'))

    def test_home_profile_login_and_assessment_templates(self):
        home_resp = self.client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertNotContains(home_resp, '</p>\n        <div class="grid')

        login_resp = self.client.post(reverse('login'), {'username': 'bad', 'password': 'bad'})
        self.assertEqual(login_resp.status_code, 200)
        self.assertContains(login_resp, 'Please enter a correct username and password')

        self.client.force_login(self.user)
        prof_resp = self.client.get(reverse('profile'))
        self.assertEqual(prof_resp.status_code, 200)
        self.assertNotContains(prof_resp, 'var(--var(--border))')

        # Invalid assessment post (missing skill_name) should preserve formal_training checked
        assess_resp = self.client.post(
            reverse('assessment'),
            {
                'skill_name': '',
                'self_rated_level': 'beginner',
                'proficiency': '50',
                'formal_training': 'on',
            },
        )
        self.assertEqual(assess_resp.status_code, 200)
        self.assertContains(assess_resp, 'checked')

    def test_recommendations_template_renders_without_template_syntax_error(self):
        Recommendation.objects.create(
            user=self.user,
            title='Career Readiness',
            description='72% ready for your career goals',
            source='groq_analysis',
        )
        self.client.force_login(self.user)
        resp = self.client.get(reverse('recommendations'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'style="width: 72%"')
        self.assertNotContains(resp, 'hover-bg-')

    def test_recommendations_handles_missing_key_and_api_errors_gracefully(self):
        self.client.force_login(self.user)
        with patch.dict(os.environ, {'GROQ_API_KEY': ''}):
            resp = self.client.post(reverse('recommendations'), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'AI service is not configured')

        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.groq.Groq'
        ) as mock_groq:
            mock_groq.return_value.chat.completions.create.side_effect = RuntimeError('rate limit exceeded')
            resp2 = self.client.post(reverse('recommendations'), follow=True)
        self.assertEqual(resp2.status_code, 200)
        self.assertContains(resp2, 'AI service is temporarily busy')

        AIRateLimit.objects.all().delete()
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.groq.Groq'
        ) as mock_groq:
            mock_choice = MagicMock()
            mock_choice.message.content = 'not-valid-json'
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            resp3 = self.client.post(reverse('recommendations'), follow=True)
        self.assertEqual(resp3.status_code, 200)
        self.assertContains(resp3, 'unexpected format')

    def test_learning_roadmap_post_redirects_and_handles_errors(self):
        self.client.force_login(self.user)
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.groq.Groq'
        ) as mock_groq:
            payload = {
                'roadmap_title': 'Python Path',
                'final_goal': 'Software Engineer',
                'total_duration': '8 weeks',
                'weeks': [
                    {
                        'week_number': 1,
                        'title': 'Python Basics',
                        'description': 'Learn syntax and data structures',
                        'estimated_time': '5 hours',
                        'resource_links': [],
                    }
                ],
            }
            mock_choice = MagicMock()
            mock_choice.message.content = json.dumps(payload)
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

            resp = self.client.post(reverse('roadmap'), follow=True)

        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Python Path')
        self.assertNotContains(resp, 'ml-8 bg-white')
        self.assertContains(resp, 'Generate New Roadmap')

        with patch.dict(os.environ, {'GROQ_API_KEY': ''}):
            err_resp = self.client.post(reverse('roadmap'), follow=True)
        self.assertEqual(err_resp.status_code, 200)
        self.assertContains(err_resp, 'AI service is not configured')

    def test_groq_model_default_and_fenced_json_parsing(self):
        self.assertEqual(settings.GROQ_MODEL, 'openai/gpt-oss-120b')
        self.client.force_login(self.user)
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.groq.Groq'
        ) as mock_groq:
            fenced = '```json\n{"current_skills": ["Python"], "missing_skills": ["SQL"], "recommended_skills": ["SQL"], "career_readiness": 65, "next_steps": ["Practice"]}\n```'
            mock_choice = MagicMock()
            mock_choice.message.content = fenced
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

            resp = self.client.post(reverse('recommendations'), follow=True)
            self.assertEqual(resp.status_code, 200)
            kwargs = mock_groq.return_value.chat.completions.create.call_args.kwargs
            self.assertEqual(kwargs['model'], settings.GROQ_MODEL)
            self.assertNotIn('llama', kwargs['model'].lower())
            self.assertContains(resp, 'style="width: 65%"')

    def test_herascend_rename_and_preserved_table_names(self):
        self.assertEqual(Profile._meta.db_table, 'core_profile')
        self.assertEqual(SkillAssessment._meta.db_table, 'core_skillassessment')
        self.assertEqual(Recommendation._meta.db_table, 'core_recommendation')

        home_resp = self.client.get(reverse('home'))
        self.assertContains(home_resp, '<title>Home - HerAscend</title>')
        self.assertContains(home_resp, 'HerAscend')
        self.assertNotContains(home_resp, 'SkillHer')

        self.assertIn(
            'web: gunicorn herascend.wsgi',
            (settings.BASE_DIR / 'Procfile').read_text(encoding='utf-8').strip(),
        )


@override_settings(
    SECURE_SSL_REDIRECT=False,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class Phase3PartARegistrationProfileTests(TestCase):
    def test_registration_unique_email_and_verification_flow(self):
        # Missing full_name / invalid email rejected
        bad_resp = self.client.post(
            reverse('register'),
            {
                'full_name': '',
                'username': 'asha',
                'email': 'not-an-email',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='asha').exists())

        # Valid registration sends verification email and blocks login until verified
        resp = self.client.post(
            reverse('register'),
            {
                'full_name': 'Asha Devi',
                'username': 'asha',
                'email': 'Asha@Example.com',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
        )
        self.assertRedirects(resp, reverse('login'))
        user = User.objects.get(username='asha')
        self.assertEqual(user.first_name, 'Asha Devi')
        self.assertEqual(user.email, 'asha@example.com')
        self.assertFalse(user.profile.email_verified)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/verify-email/', mail.outbox[0].body)

        # Duplicate email (different case) rejected
        dup_resp = self.client.post(
            reverse('register'),
            {
                'full_name': 'Asha Two',
                'username': 'asha2',
                'email': 'ASHA@example.com',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertContains(dup_resp, 'already exists')
        self.assertFalse(User.objects.filter(username='asha2').exists())

        # Unverified user cannot log in
        login_blocked = self.client.post(
            reverse('login'),
            {'username': 'asha', 'password': 'StrongPass123!'},
        )
        self.assertEqual(login_blocked.status_code, 200)
        self.assertContains(login_blocked, 'Please verify your email address')

        # Extract verification path and verify
        body = mail.outbox[0].body
        verify_path = [line.strip() for line in body.splitlines() if '/verify-email/' in line][0]
        verify_path = verify_path.split('http://testserver', 1)[-1]
        verify_resp = self.client.get(verify_path)
        self.assertRedirects(verify_resp, reverse('login'))
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.email_verified)

        # Verified user can log in via email or username
        login_ok = self.client.post(
            reverse('login'),
            {'username': 'asha@example.com', 'password': 'StrongPass123!'},
        )
        self.assertRedirects(login_ok, reverse('dashboard'), fetch_redirect_response=False)

    def test_invalid_verification_link_and_resend(self):
        User.objects.create_user(username='unverified', email='u@example.com', password='StrongPass123!')
        user = User.objects.get(username='unverified')
        Profile.objects.create(user=user, email_verified=False)

        bad_verify = self.client.get(reverse('verify_email', kwargs={'uidb64': 'bad', 'token': 'bad'}), follow=True)
        self.assertContains(bad_verify, 'invalid or has expired')

        resend_resp = self.client.post(reverse('resend_verification'), {'email': 'u@example.com'}, follow=True)
        self.assertEqual(resend_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_existing_users_without_profile_or_with_default_verified_not_locked_out(self):
        legacy_no_profile = User.objects.create_user(username='legacy1', password='StrongPass123!')
        resp1 = self.client.post(reverse('login'), {'username': 'legacy1', 'password': 'StrongPass123!'})
        self.assertRedirects(resp1, reverse('dashboard'), fetch_redirect_response=False)
        self.client.post(reverse('logout'))

        legacy_with_profile = User.objects.create_user(username='legacy2', password='StrongPass123!')
        Profile.objects.create(user=legacy_with_profile)
        self.assertTrue(legacy_with_profile.profile.email_verified)
        resp2 = self.client.post(reverse('login'), {'username': 'legacy2', 'password': 'StrongPass123!'})
        self.assertRedirects(resp2, reverse('dashboard'), fetch_redirect_response=False)

    def test_profile_and_assessment_server_side_validation_and_flow(self):
        user = User.objects.create_user(username='flowuser', email='flow@example.com', password='StrongPass123!')
        Profile.objects.create(user=user, email_verified=True)
        self.client.force_login(user)

        # Missing required education / interests / career_goal / experience_level
        bad_prof = self.client.post(
            reverse('profile'),
            {'education': '', 'interests': 'AI', 'career_goal': '', 'experience_level': '', 'bio': ''},
        )
        self.assertEqual(bad_prof.status_code, 200)
        self.assertContains(bad_prof, 'Education is required')

        # HTML injection rejected
        xss_prof = self.client.post(
            reverse('profile'),
            {
                'education': '<script>alert(1)</script>',
                'interests': 'Data Science, Python',
                'career_goal': 'Data Analyst',
                'experience_level': 'beginner',
                'bio': 'Hello',
            },
        )
        self.assertEqual(xss_prof.status_code, 200)
        self.assertContains(xss_prof, 'cannot contain angle brackets')

        # Valid first-time profile redirects to assessment
        ok_prof = self.client.post(
            reverse('profile'),
            {
                'education': "Bachelor's Degree",
                'interests': 'Data Science, Python',
                'career_goal': 'Data Analyst',
                'experience_level': 'beginner',
                'bio': 'Learning analytics',
            },
        )
        self.assertRedirects(ok_prof, reverse('assessment'))

        # Invalid assessment skill_name rejected
        bad_assess = self.client.post(
            reverse('assessment'),
            {'skill_name': '<img src=x>', 'self_rated_level': 'beginner', 'proficiency': '50'},
        )
        self.assertEqual(bad_assess.status_code, 200)
        self.assertContains(bad_assess, 'cannot contain angle brackets')


@override_settings(SECURE_SSL_REDIRECT=False)
class Phase3PartBResourceRetrievalTests(TestCase):
    def test_build_search_terms_excludes_pii_and_deduplicates(self):
        terms = build_search_terms(
            skill_name='Python',
            career_goal='Data Analyst',
            interests='python, SQL, Data Visualization',
        )
        self.assertEqual(terms, ['Python', 'Data Analyst', 'SQL', 'Data Visualization'])

    def test_youtube_safe_search_and_db_cache_hit(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'items': [
                {
                    'id': {'videoId': 'abc123XYZ'},
                    'snippet': {
                        'title': 'Python for Beginners',
                        'channelTitle': 'Tech Academy',
                        'thumbnails': {'medium': {'url': 'https://i.ytimg.com/vi/abc123XYZ/mqdefault.jpg'}},
                    },
                }
            ]
        }
        with patch.dict(os.environ, {'YOUTUBE_API_KEY': 'test-yt-key'}), patch(
            'core.services.resources.httpx.get', return_value=mock_resp
        ) as mock_get:
            first = fetch_youtube_resources('Python', max_results=3)
            second = fetch_youtube_resources('python', max_results=3)

        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]['link'], 'https://www.youtube.com/watch?v=abc123XYZ')
        self.assertEqual(first[0]['channel'], 'Tech Academy')
        self.assertEqual(first, second)
        # Second call served from ResourceCache without hitting HTTP again
        self.assertEqual(mock_get.call_count, 1)
        self.assertEqual(mock_get.call_args.kwargs['params']['safeSearch'], 'strict')

    def test_youtube_timeout_falls_back_to_stale_cache(self):
        ResourceCache.objects.create(
            source='youtube',
            query_key='sql',
            payload=[{'title': 'Cached SQL', 'channel': 'Chan', 'thumbnail': '', 'link': 'https://www.youtube.com/watch?v=sql1'}],
            expires_at=timezone.now() - timedelta(hours=1),
        )
        with patch.dict(os.environ, {'YOUTUBE_API_KEY': 'test-yt-key'}), patch(
            'core.services.resources.httpx.get', side_effect=httpx.TimeoutException('timeout')
        ):
            items = fetch_youtube_resources('SQL')
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['title'], 'Cached SQL')

    def test_wikipedia_sends_user_agent_and_caches(self):
        search_resp = MagicMock(status_code=200)
        search_resp.json.return_value = {'query': {'search': [{'title': 'Python (programming language)'}]}}
        summary_resp = MagicMock(status_code=200)
        summary_resp.json.return_value = {
            'title': 'Python (programming language)',
            'extract': 'Python is a high-level programming language.',
            'content_urls': {'desktop': {'page': 'https://en.wikipedia.org/wiki/Python_(programming_language)'}},
        }

        with patch('core.services.resources.httpx.get', side_effect=[search_resp, summary_resp]) as mock_get:
            res = fetch_wikipedia_summary('Python')
            res_cached = fetch_wikipedia_summary('python')

        self.assertIsNotNone(res)
        self.assertEqual(res['link'], 'https://en.wikipedia.org/wiki/Python_(programming_language)')
        self.assertEqual(res, res_cached)
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(mock_get.call_args_list[0].kwargs['headers']['User-Agent'], WIKIPEDIA_USER_AGENT)

    def test_nsdc_seeded_resources_and_fault_isolation(self):
        self.assertEqual(SkillIndiaResource.objects.filter(is_active=True).count(), 6)
        nsdc = fetch_skill_india_resources(['Python', 'Data Science'], limit=3)
        self.assertEqual(len(nsdc), 3)
        self.assertTrue(all(item['link'].startswith('https://') and item['last_verified'] for item in nsdc))

        # If YouTube fails completely, Wikipedia and NSDC still succeed
        with patch('core.services.resources.fetch_youtube_resources', side_effect=RuntimeError('YouTube down')), patch(
            'core.services.resources.fetch_wikipedia_summary',
            return_value={'title': 'Python', 'summary': 'High-level language.', 'link': 'https://en.wikipedia.org/wiki/Python_(programming_language)'},
        ):
            bundle = retrieve_learning_resources(skill_name='Python', career_goal='Data Analyst', interests='SQL')

        self.assertEqual(bundle['youtube'], [])
        self.assertEqual(len(bundle['wikipedia']), 1)
        self.assertGreaterEqual(len(bundle['nsdc']), 1)
        self.assertIn('https://en.wikipedia.org/wiki/Python_(programming_language)', bundle['allowed_links'])

    def test_production_without_smtp_logs_error_and_uses_smtp_backend(self):
        env_prod = os.environ.copy()
        env_prod['DEBUG'] = 'False'
        env_prod['SECRET_KEY'] = 'prod-secret-key-at-least-50-characters-long-for-testing-12345'
        env_prod['DATABASE_URL'] = 'postgres://user:pass@localhost:5432/db'
        env_prod['EMAIL_HOST'] = ''
        env_prod['EMAIL_BACKEND'] = ''
        res = subprocess.run(
            [
                sys.executable,
                '-c',
                'import herascend.settings as s; print("BACKEND=" + s.EMAIL_BACKEND)',
            ],
            env=env_prod,
            capture_output=True,
            text=True,
            cwd=settings.BASE_DIR,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn('BACKEND=django.core.mail.backends.dummy.EmailBackend', res.stdout)
        self.assertIn('Email delivery is not configured in production', res.stderr)

    def test_env_example_contains_required_keys(self):
        content = (settings.BASE_DIR / '.env.example').read_text(encoding='utf-8')
        for key in (
            'SECRET_KEY=',
            'DATABASE_URL=',
            'GROQ_API_KEY=',
            'GROQ_MODEL=',
            'YOUTUBE_API_KEY=',
            'EMAIL_HOST=',
            'EMAIL_PORT=',
            'EMAIL_USE_TLS=',
            'EMAIL_HOST_USER=',
            'EMAIL_HOST_PASSWORD=',
            'DEFAULT_FROM_EMAIL=',
            'CSRF_TRUSTED_ORIGINS=',
        ):
            self.assertIn(key, content)

    def test_csrf_trusted_origins_and_build_sh_and_no_youtube_key_leak(self):
        env_test = os.environ.copy()
        env_test['DEBUG'] = 'True'
        env_test['CSRF_TRUSTED_ORIGINS'] = 'https://herascend.onrender.com, https://example.com'
        res = subprocess.run(
            [sys.executable, '-c', 'import herascend.settings as s; print(s.CSRF_TRUSTED_ORIGINS)'],
            env=env_test,
            capture_output=True,
            text=True,
            cwd=settings.BASE_DIR,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("'https://herascend.onrender.com'", res.stdout)
        self.assertIn("'https://example.com'", res.stdout)

        build_sh = (settings.BASE_DIR / 'build.sh').read_text(encoding='utf-8')
        self.assertIn('python manage.py collectstatic --no-input', build_sh)
        self.assertIn('python manage.py migrate', build_sh)
        self.assertIn('python manage.py createsuperuser --noinput || true', build_sh)

        secret_key = 'MY_SUPER_SECRET_YT_KEY_999'
        with patch.dict(os.environ, {'YOUTUBE_API_KEY': secret_key}), patch(
            'core.services.resources.httpx.get',
            side_effect=httpx.RequestError(f'Failed requesting https://www.googleapis.com/youtube/v3/search?key={secret_key}'),
        ), self.assertLogs('core.services.resources', level='WARNING') as cm:
            items = fetch_youtube_resources('Django')
        self.assertEqual(items, [])
        self.assertNotIn(secret_key, '\n'.join(cm.output))


@override_settings(SECURE_SSL_REDIRECT=False)
class Phase3PartCAIOutputTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='priya_user',
            first_name='Priya Sharma',
            email='priya.secret@example.com',
            password='StrongPass123!',
        )
        self.other_user = User.objects.create_user(
            username='other_user',
            email='other@example.com',
            password='StrongPass123!',
        )
        self.profile = Profile.objects.create(
            user=self.user,
            education="Bachelor's in CS",
            interests='Python, Data Science',
            career_goal='Data Analyst',
            experience_level='beginner',
            email_verified=True,
        )
        self.assessment = SkillAssessment.objects.create(
            user=self.user,
            skill_name='Python',
            self_rated_level='beginner',
            proficiency=45,
            confidence_level=3,
        )
        self.sample_resources = {
            'terms': ['Python', 'Data Analyst'],
            'youtube': [
                {
                    'title': 'Python Tutorial',
                    'channel': 'CodeLab',
                    'thumbnail': 'https://i.ytimg.com/vi/xyz/mqdefault.jpg',
                    'link': 'https://www.youtube.com/watch?v=xyz',
                }
            ],
            'wikipedia': [
                {
                    'title': 'Python (programming language)',
                    'summary': 'High-level language.',
                    'link': 'https://en.wikipedia.org/wiki/Python_(programming_language)',
                }
            ],
            'nsdc': [
                {
                    'title': 'FutureSkills Prime',
                    'organization': 'MeitY & NASSCOM',
                    'resource_type': 'Course Platform',
                    'description': 'Digital skilling',
                    'link': 'https://www.futureskillsprime.in/',
                    'last_verified': '2026-12-12',
                }
            ],
            'allowed_links': [
                'https://www.youtube.com/watch?v=xyz',
                'https://en.wikipedia.org/wiki/Python_(programming_language)',
                'https://www.futureskillsprime.in/',
            ],
        }

    def test_no_pii_in_groq_prompt_and_only_retrieved_links_allowed(self):
        ctx = build_ai_context(self.profile, self.assessment, [self.assessment], self.sample_resources)
        self.assertNotIn('Priya Sharma', ctx)
        self.assertNotIn('priya.secret@example.com', ctx)
        self.assertNotIn('priya_user', ctx)
        self.assertIn('Data Analyst', ctx)

        filtered = filter_allowed_links(
            ['https://www.youtube.com/watch?v=xyz', 'https://invented-fake-course.example.com/'],
            self.sample_resources['allowed_links'],
        )
        self.assertEqual(filtered, ['https://www.youtube.com/watch?v=xyz'])

    def test_recommendations_history_preserved_on_new_batch_and_on_failure(self):
        self.client.force_login(self.user)
        payload1 = {
            'current_skills': ['Python basics'],
            'missing_skills': ['SQL'],
            'top_skills': [{'skill': 'SQL', 'reason': 'Core for analysts', 'priority': 'High'}],
            'career_readiness': 55,
            'next_steps': ['Practice SQL queries'],
            'recommended_links': ['https://www.youtube.com/watch?v=xyz', 'https://fake.example.com/bad'],
        }
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_choice = MagicMock()
            mock_choice.message.content = json.dumps(payload1)
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            r1 = self.client.post(reverse('recommendations'), follow=True)
        self.assertEqual(r1.status_code, 200)
        first_batch_count = Recommendation.objects.filter(user=self.user).values('batch_id').distinct().count()
        self.assertEqual(first_batch_count, 1)

        # Second call within 2 minutes is rate-limited
        rate_limited = self.client.post(reverse('recommendations'), follow=True)
        self.assertContains(rate_limited, 'Please wait')

        # After cooldown expires, failed Groq call keeps previous batch intact AND does NOT consume cooldown
        AIRateLimit.objects.all().delete()
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_groq.return_value.chat.completions.create.side_effect = RuntimeError('API down')
            r_fail = self.client.post(reverse('recommendations'), follow=True)
        self.assertContains(r_fail, 'Previous results were kept')
        self.assertEqual(Recommendation.objects.filter(user=self.user).values('batch_id').distinct().count(), 1)
        self.assertFalse(AIRateLimit.objects.filter(user=self.user).exists())
        # User can immediately retry after a failed generation and succeed
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_choice = MagicMock()
            mock_choice.message.content = json.dumps(payload1)
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            r_retry = self.client.post(reverse('recommendations'), follow=True)
        self.assertEqual(r_retry.status_code, 200)
        self.assertEqual(Recommendation.objects.filter(user=self.user).values('batch_id').distinct().count(), 2)

    def test_roadmap_saved_in_db_and_week_completion_owner_checked(self):
        self.client.force_login(self.user)
        roadmap_payload = {
            'roadmap_title': 'Data Analyst 2-Week Plan',
            'final_goal': 'Data Analyst',
            'total_duration': '2 weeks',
            'weeks': [
                {
                    'week_number': 1,
                    'title': 'Python & Pandas',
                    'description': 'Dataframes and cleaning',
                    'estimated_time': '6 hours',
                    'resource_links': ['https://www.youtube.com/watch?v=xyz', 'https://fake.example.com/nope'],
                },
                {
                    'week_number': 2,
                    'title': 'SQL Foundations',
                    'description': 'Joins and aggregations',
                    'estimated_time': '6 hours',
                    'resource_links': ['https://www.futureskillsprime.in/'],
                },
            ],
        }
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_choice = MagicMock()
            mock_choice.message.content = json.dumps(roadmap_payload)
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            resp = self.client.post(reverse('roadmap'), follow=True)

        self.assertEqual(resp.status_code, 200)
        roadmap = LearningRoadmap.objects.get(user=self.user)
        self.assertEqual(roadmap.weeks.count(), 2)
        week1 = roadmap.weeks.get(week_number=1)
        self.assertEqual(len(week1.resources), 1)
        self.assertEqual(week1.resources[0]['link'], 'https://www.youtube.com/watch?v=xyz')

        # Toggle week 1 complete
        toggle_resp = self.client.post(reverse('toggle_roadmap_week', kwargs={'week_id': week1.id}), follow=True)
        self.assertEqual(toggle_resp.status_code, 200)
        week1.refresh_from_db()
        self.assertTrue(week1.is_completed)
        self.assertEqual(roadmap.completion_percentage, 50)

        # Other user cannot toggle this week
        self.client.force_login(self.other_user)
        forbidden = self.client.post(reverse('toggle_roadmap_week', kwargs={'week_id': week1.id}))
        self.assertEqual(forbidden.status_code, 404)

    def test_career_guidance_sdgs_disclaimer_and_dashboard_display(self):
        self.client.force_login(self.user)
        guidance_payload = {
            'summary': 'Strong potential for entry-level data roles.',
            'job_roles': [{'role': 'Junior Data Analyst', 'description': 'Analyze datasets', 'why_fit': 'Python foundation'}],
            'growth_paths': [{'stage': 'Entry Level', 'timeline': '0-6 months', 'focus': 'SQL & Excel'}],
            'sdg_notes': {'sdg4': 'Lifelong learning', 'sdg5': 'Women in tech', 'sdg8': 'Quality employment'},
        }
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_choice = MagicMock()
            mock_choice.message.content = json.dumps(guidance_payload)
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            resp = self.client.post(reverse('career_guidance'), follow=True)

        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'not a job guarantee')
        self.assertContains(resp, 'Junior Data Analyst')
        self.assertContains(resp, 'https://sdgs.un.org/goals/goal4')
        self.assertContains(resp, 'https://sdgs.un.org/goals/goal5')
        self.assertContains(resp, 'https://sdgs.un.org/goals/goal8')
        self.assertContains(resp, 'data-loading-form')

        dash = self.client.get(reverse('dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, 'Recommended Resources')
        self.assertContains(dash, 'Junior Data Analyst')
        self.assertContains(dash, 'Roadmap Progress')

    def test_failed_roadmap_and_guidance_keep_previous_and_allow_retry(self):
        self.client.force_login(self.user)
        # Seed existing roadmap & guidance
        existing_rm = LearningRoadmap.objects.create(user=self.user, title='Existing Roadmap', final_goal='DA')
        RoadmapWeek.objects.create(roadmap=existing_rm, week_number=1, title='W1', description='D1')
        existing_cg = CareerGuidance.objects.create(user=self.user, summary='Existing Guidance')

        # Failed roadmap generation keeps existing and does not consume rate limit
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_groq.return_value.chat.completions.create.side_effect = RuntimeError('timeout')
            r_rm_fail = self.client.post(reverse('roadmap'), follow=True)
        self.assertContains(r_rm_fail, 'Previous results were kept')
        self.assertEqual(LearningRoadmap.objects.filter(user=self.user).count(), 1)
        self.assertFalse(AIRateLimit.objects.filter(user=self.user).exists())
        # Immediate retry succeeds
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_choice = MagicMock()
            mock_choice.message.content = json.dumps({
                'roadmap_title': 'New Roadmap',
                'final_goal': 'DA',
                'total_duration': '2 weeks',
                'weeks': [{'week_number': 1, 'title': 'SQL', 'description': 'Queries', 'estimated_time': '4h', 'resource_links': []}],
            })
            mock_groq.return_value.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            r_rm_ok = self.client.post(reverse('roadmap'), follow=True)
        self.assertEqual(r_rm_ok.status_code, 200)
        self.assertEqual(LearningRoadmap.objects.filter(user=self.user).count(), 2)

        # Failed career guidance keeps existing and does not consume rate limit
        AIRateLimit.objects.all().delete()
        with patch.dict(os.environ, {'GROQ_API_KEY': 'fake-key'}), patch(
            'core.views.retrieve_learning_resources', return_value=self.sample_resources
        ), patch('core.views.groq.Groq') as mock_groq:
            mock_groq.return_value.chat.completions.create.side_effect = RuntimeError('API error')
            r_cg_fail = self.client.post(reverse('career_guidance'), follow=True)
        self.assertContains(r_cg_fail, 'Previous results were kept')
        self.assertEqual(CareerGuidance.objects.filter(user=self.user).count(), 1)
        self.assertFalse(AIRateLimit.objects.filter(user=self.user).exists())


@override_settings(SECURE_SSL_REDIRECT=False)
class Phase4ACrudResourcesBookmarksTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner', email='owner@example.com', password='StrongPass123!')
        self.other = User.objects.create_user(username='other', email='other@example.com', password='StrongPass123!')
        Profile.objects.create(user=self.owner, education='BTech', interests='Python', career_goal='Dev', experience_level='beginner', email_verified=True)
        Profile.objects.create(user=self.other, education='BSc', interests='Design', career_goal='UX', experience_level='beginner', email_verified=True)
        self.assessment = SkillAssessment.objects.create(user=self.owner, skill_name='Python', self_rated_level='beginner', proficiency=40)

    def test_assessment_history_edit_delete_and_owner_checks(self):
        self.client.force_login(self.owner)
        hist = self.client.get(reverse('assessment_history'), {'q': 'Python', 'level': 'beginner'})
        self.assertEqual(hist.status_code, 200)
        self.assertContains(hist, 'Python')

        edit_resp = self.client.post(
            reverse('assessment_edit', kwargs={'assessment_id': self.assessment.id}),
            {'skill_name': 'Python 3', 'self_rated_level': 'intermediate', 'proficiency': '70'},
        )
        self.assertRedirects(edit_resp, reverse('assessment_history'))
        self.assessment.refresh_from_db()
        self.assertEqual(self.assessment.skill_name, 'Python 3')

        # Other user cannot edit or delete owner's assessment
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('assessment_edit', kwargs={'assessment_id': self.assessment.id})).status_code, 404)
        self.assertEqual(self.client.post(reverse('assessment_delete', kwargs={'assessment_id': self.assessment.id})).status_code, 404)

        # Owner can delete
        self.client.force_login(self.owner)
        del_resp = self.client.post(reverse('assessment_delete', kwargs={'assessment_id': self.assessment.id}))
        self.assertRedirects(del_resp, reverse('assessment_history'))
        self.assertFalse(SkillAssessment.objects.filter(pk=self.assessment.id).exists())

    def test_recommendation_batch_and_roadmap_delete_owner_checks(self):
        rec = Recommendation.objects.create(user=self.owner, title='Career Readiness', description='50%', source='groq_analysis')
        rm = LearningRoadmap.objects.create(user=self.owner, title='My Roadmap', final_goal='Dev')

        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse('delete_recommendation_batch', kwargs={'batch_id': rec.batch_id})).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_roadmap', kwargs={'roadmap_id': rm.id})).status_code, 404)

        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(reverse('delete_recommendation_batch', kwargs={'batch_id': rec.batch_id})), reverse('recommendations'))
        self.assertFalse(Recommendation.objects.filter(pk=rec.id).exists())

        self.assertRedirects(self.client.post(reverse('delete_roadmap', kwargs={'roadmap_id': rm.id})), reverse('roadmap'))
        self.assertFalse(LearningRoadmap.objects.filter(pk=rm.id).exists())

    def test_resources_search_filter_bookmarks_and_watched_videos(self):
        self.client.force_login(self.owner)
        sample = {
            'terms': ['Python'],
            'youtube': [{'title': 'YT Python', 'channel': 'Chan', 'thumbnail': 'https://i.ytimg.com/vi/1/mq.jpg', 'link': 'https://www.youtube.com/watch?v=1'}],
            'wikipedia': [{'title': 'Python Wiki', 'summary': 'Language', 'link': 'https://en.wikipedia.org/wiki/Python_(programming_language)'}],
            'nsdc': [],
            'allowed_links': [],
        }
        with patch('core.views.retrieve_learning_resources', return_value=sample):
            res_page = self.client.get(reverse('resources'), {'source': 'youtube', 'q': 'YT'})
        self.assertEqual(res_page.status_code, 200)
        self.assertContains(res_page, 'YT Python')
        self.assertNotContains(res_page, 'Python Wiki')

        # Toggle bookmark & watched video
        self.client.post(reverse('toggle_bookmark'), {
            'url': 'https://www.youtube.com/watch?v=1',
            'title': 'YT Python',
            'source': 'youtube',
            'next': reverse('bookmarks'),
        })
        self.client.post(reverse('toggle_watched_video'), {
            'url': 'https://www.youtube.com/watch?v=1',
            'title': 'YT Python',
            'channel': 'Chan',
            'next': reverse('bookmarks'),
        })
        self.assertTrue(Bookmark.objects.filter(user=self.owner, url='https://www.youtube.com/watch?v=1').exists())
        self.assertTrue(WatchedVideo.objects.filter(user=self.owner, url='https://www.youtube.com/watch?v=1').exists())

        bm_page = self.client.get(reverse('bookmarks'), {'q': 'YT', 'source': 'youtube'})
        self.assertEqual(bm_page.status_code, 200)
        self.assertContains(bm_page, 'YT Python')

        # Other user sees empty bookmarks (isolation)
        self.client.force_login(self.other)
        other_bm = self.client.get(reverse('bookmarks'))
        self.assertNotContains(other_bm, 'YT Python')


@override_settings(
    SECURE_SSL_REDIRECT=False,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class Phase4BAuthSettingsAccessibilityTests(TestCase):
    def test_email_verification_not_required_allows_immediate_login_and_disables_reset(self):
        with override_settings(EMAIL_VERIFICATION_REQUIRED=False):
            reg = self.client.post(
                reverse('register'),
                {
                    'full_name': 'Meera Nair',
                    'username': 'meera',
                    'email': 'meera@example.com',
                    'password1': 'StrongPass123!',
                    'password2': 'StrongPass123!',
                },
            )
            self.assertRedirects(reg, reverse('login'))
            self.assertEqual(len(mail.outbox), 0)

            login_resp = self.client.post(
                reverse('login'),
                {'username': 'meera', 'password': 'StrongPass123!'},
            )
            self.assertRedirects(login_resp, reverse('dashboard'), fetch_redirect_response=False)

            reset_get = self.client.get(reverse('password_reset'))
            self.assertContains(reset_get, 'unavailable')
            reset_post = self.client.post(reverse('password_reset'), {'email': 'meera@example.com'})
            self.assertContains(reset_post, 'unavailable')
            self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_and_change_password_and_delete_account(self):
        user = User.objects.create_user(
            username='kavya',
            first_name='Kavya',
            email='kavya@example.com',
            password='OldStrongPass123!',
        )
        Profile.objects.create(user=user, email_verified=True)

        # Password reset email sent when EMAIL_VERIFICATION_REQUIRED=True
        with override_settings(EMAIL_VERIFICATION_REQUIRED=True):
            pr = self.client.post(reverse('password_reset'), {'email': 'kavya@example.com'})
            self.assertRedirects(pr, reverse('password_reset_done'))
            self.assertEqual(len(mail.outbox), 1)
            self.assertIn('/reset/', mail.outbox[0].body)

        # Change password while logged in
        self.client.force_login(user)
        pc = self.client.post(
            reverse('password_change'),
            {
                'old_password': 'OldStrongPass123!',
                'new_password1': 'NewStrongPass456!',
                'new_password2': 'NewStrongPass456!',
            },
        )
        self.assertRedirects(pc, reverse('password_change_done'))
        user.refresh_from_db()
        self.assertTrue(user.check_password('NewStrongPass456!'))

        # Settings & wrong password does not delete account
        settings_resp = self.client.get(reverse('settings'))
        self.assertEqual(settings_resp.status_code, 200)
        bad_del = self.client.post(reverse('delete_account'), {'password': 'WrongPassword'}, follow=True)
        self.assertContains(bad_del, 'Incorrect password')
        self.assertTrue(User.objects.filter(pk=user.id).exists())

        # Correct password deletes account
        ok_del = self.client.post(reverse('delete_account'), {'password': 'NewStrongPass456!'})
        self.assertRedirects(ok_del, reverse('home'))
        self.assertFalse(User.objects.filter(pk=user.id).exists())

    def test_privacy_mobile_menu_accessibility_and_admin_registrations(self):
        from django.contrib import admin
        from django.apps import apps

        priv = self.client.get(reverse('privacy'))
        self.assertEqual(priv.status_code, 200)
        self.assertContains(priv, 'Privacy Policy')
        self.assertContains(priv, 'id="mobile-menu-toggle"')
        self.assertContains(priv, 'id="mobile-menu"')
        self.assertContains(priv, 'aria-expanded="false"')
        self.assertContains(priv, 'Skip to content')
        self.assertContains(priv, 'id="main-content"')

        core_models = apps.get_app_config('core').get_models()
        for model in core_models:
            self.assertIn(model, admin.site._registry, f'{model.__name__} is not registered in admin')


@override_settings(SECURE_SSL_REDIRECT=False)
class Step1EmailRelayTests(TestCase):
    def test_relay_backend_sends_https_post_with_secret_and_handles_failure_safely(self):
        from django.core.mail import send_mail

        secret = 'relay-super-secret-xyz-999'
        mock_ok = MagicMock(status_code=200)
        mock_ok.raise_for_status.return_value = None

        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND='core.email_backend.RelayEmailBackend',
            EMAIL_RELAY_URL='https://relay.example.vercel.app/api/send',
            EMAIL_RELAY_SECRET=secret,
        ), patch('core.email_backend.httpx.post', return_value=mock_ok) as mock_post:
            sent = send_mail('Hello', 'Body text', 'noreply@herascend.local', ['user@example.com'])

        self.assertEqual(sent, 1)
        self.assertEqual(mock_post.call_count, 1)
        self.assertEqual(mock_post.call_args.kwargs['headers']['x-relay-secret'], secret)
        self.assertEqual(mock_post.call_args.kwargs['timeout'], 10.0)

        # Reject non-HTTPS in production
        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND='core.email_backend.RelayEmailBackend',
            EMAIL_RELAY_URL='http://insecure.example.com/api/send',
            EMAIL_RELAY_SECRET=secret,
        ):
            with self.assertRaises(RuntimeError):
                send_mail('Hello', 'Body', 'a@b.com', ['c@d.com'])

        # Timeout never logs secret
        with override_settings(
            DEBUG=False,
            EMAIL_BACKEND='core.email_backend.RelayEmailBackend',
            EMAIL_RELAY_URL='https://relay.example.vercel.app/api/send',
            EMAIL_RELAY_SECRET=secret,
        ), patch('core.email_backend.httpx.post', side_effect=httpx.TimeoutException('timeout')), self.assertLogs(
            'core.email_backend', level='ERROR'
        ) as cm:
            sent_fail = send_mail('Hello', 'Body', 'a@b.com', ['c@d.com'], fail_silently=True)
        self.assertEqual(sent_fail, 0)
        self.assertNotIn(secret, '\n'.join(cm.output))

    def test_unconfigured_email_does_not_lock_out_or_claim_sent(self):
        with override_settings(
            EMAIL_VERIFICATION_REQUIRED=True,
            EMAIL_BACKEND='django.core.mail.backends.dummy.EmailBackend',
        ):
            reg = self.client.post(
                reverse('register'),
                {
                    'full_name': 'Nisha Rao',
                    'username': 'nisha',
                    'email': 'nisha@example.com',
                    'password1': 'StrongPass123!',
                    'password2': 'StrongPass123!',
                },
                follow=True,
            )
            self.assertNotContains(reg, 'check your email to verify')
            user = User.objects.get(username='nisha')
            self.assertTrue(user.profile.email_verified)

            login_resp = self.client.post(reverse('login'), {'username': 'nisha', 'password': 'StrongPass123!'})
            self.assertRedirects(login_resp, reverse('dashboard'), fetch_redirect_response=False)

            reset_get = self.client.get(reverse('password_reset'))
            self.assertContains(reset_get, 'unavailable')

    def test_relay_failure_during_registration_and_reset_does_not_lock_out_or_claim_sent(self):
        with override_settings(
            DEBUG=False,
            EMAIL_VERIFICATION_REQUIRED=True,
            EMAIL_BACKEND='core.email_backend.RelayEmailBackend',
            EMAIL_RELAY_URL='https://relay.example.vercel.app/api/send',
            EMAIL_RELAY_SECRET='secret-123',
        ), patch('core.email_backend.httpx.post', side_effect=httpx.TimeoutException('timeout')):
            reg = self.client.post(
                reverse('register'),
                {
                    'full_name': 'Tara Verma',
                    'username': 'tara',
                    'email': 'tara@example.com',
                    'password1': 'StrongPass123!',
                    'password2': 'StrongPass123!',
                },
                follow=True,
            )
            self.assertContains(reg, 'could not send the verification email')
            tara = User.objects.get(username='tara')
            self.assertFalse(tara.profile.email_verified)

            # Still unverified: login is blocked until verified
            blocked = self.client.post(reverse('login'), {'username': 'tara', 'password': 'StrongPass123!'})
            self.assertEqual(blocked.status_code, 200)
            self.assertContains(blocked, 'Please verify your email address')

            # Resend failure shows error and does not claim sent
            resend_fail = self.client.post(reverse('resend_verification'), {'email': 'tara@example.com'})
            self.assertEqual(resend_fail.status_code, 200)
            self.assertContains(resend_fail, 'Unable to send verification email')

            # Password reset failure does not claim sent
            reset_resp = self.client.post(reverse('password_reset'), {'email': 'tara@example.com'})
            self.assertEqual(reset_resp.status_code, 200)
            self.assertContains(reset_resp, 'Unable to send password reset email')

        # Resend succeeds once relay recovers
        mock_ok = MagicMock(status_code=200)
        mock_ok.raise_for_status.return_value = None
        with override_settings(
            DEBUG=False,
            EMAIL_VERIFICATION_REQUIRED=True,
            EMAIL_BACKEND='core.email_backend.RelayEmailBackend',
            EMAIL_RELAY_URL='https://relay.example.vercel.app/api/send',
            EMAIL_RELAY_SECRET='secret-123',
        ), patch('core.email_backend.httpx.post', return_value=mock_ok) as mock_post:
            resend_ok = self.client.post(reverse('resend_verification'), {'email': 'tara@example.com'}, follow=True)
            self.assertEqual(mock_post.call_count, 1)
            self.assertContains(resend_ok, 'new verification link has been sent')

    def test_deploy_support_python_version_and_no_root_package_json(self):
        py_ver = (settings.BASE_DIR / '.python-version').read_text(encoding='utf-8').strip()
        self.assertTrue(py_ver.startswith('3.13'))
        self.assertFalse((settings.BASE_DIR / 'package.json').exists())

        build_sh = (settings.BASE_DIR / 'build.sh').read_text(encoding='utf-8')
        self.assertIn('pip install -r requirements.txt', build_sh)
        self.assertIn('python manage.py collectstatic --no-input', build_sh)
        self.assertIn('python manage.py migrate', build_sh)


@override_settings(SECURE_SSL_REDIRECT=False)
class Phase1QARegressionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='qa_fix_user', email='qafix@example.com', password='StrongPass123!')
        Profile.objects.create(
            user=self.user,
            education='BTech',
            interests='Python',
            career_goal='Developer',
            experience_level='beginner',
            email_verified=True,
        )

    def test_invalid_batch_uuid_and_empty_search_state(self):
        Recommendation.objects.create(user=self.user, title='Career Readiness', description='60%', source='groq_analysis')
        self.client.force_login(self.user)

        bad_uuid = self.client.get(reverse('recommendations'), {'batch': 'not-a-uuid'})
        self.assertEqual(bad_uuid.status_code, 200)
        self.assertContains(bad_uuid, '60%')

        no_match = self.client.get(reverse('recommendations'), {'q': 'nonexistent_xyz_term'})
        self.assertEqual(no_match.status_code, 200)
        self.assertContains(no_match, 'No recommendations match')
        self.assertContains(no_match, 'Reset Search')

    def test_dark_mode_textarea_select_home_and_bfcache_reset(self):
        home_resp = self.client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertNotContains(home_resp, 'bg-white/50')
        self.assertContains(home_resp, '[data-theme="dark"] .textarea')
        self.assertContains(home_resp, '[data-theme="dark"] select option')
        self.assertContains(home_resp, "window.addEventListener('pageshow'")

    def test_assessment_preserves_integer_choice_selection_on_error(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('assessment'),
            {
                'skill_name': '',
                'self_rated_level': 'intermediate',
                'years_of_experience': '2',
                'confidence_level': '4',
                'proficiency': '55',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '<option value="2" selected>')
        self.assertContains(resp, '<option value="4" selected>')


@override_settings(
    SECURE_SSL_REDIRECT=False,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class Phase2SecurityTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='sec_user_a', email='seca@example.com', password='StrongPass123!')
        self.user_b = User.objects.create_user(username='sec_user_b', email='secb@example.com', password='StrongPass123!')
        Profile.objects.create(user=self.user_a, education='BTech', interests='Python', career_goal='Dev', experience_level='beginner', email_verified=True)
        Profile.objects.create(user=self.user_b, education='BSc', interests='Design', career_goal='UX', experience_level='beginner', email_verified=True)

    def test_production_security_headers_and_zero_deploy_warnings(self):
        env_prod = os.environ.copy()
        env_prod['DEBUG'] = 'False'
        env_prod['SECRET_KEY'] = 'prod-secret-key-at-least-50-characters-long-for-testing-12345'
        env_prod['DATABASE_URL'] = 'postgres://user:pass@localhost:5432/herascend'
        env_prod['EMAIL_RELAY_URL'] = 'https://relay.example.vercel.app/api/send'
        env_prod['EMAIL_RELAY_SECRET'] = 'test-relay-secret'
        res = subprocess.run(
            [sys.executable, 'manage.py', 'check', '--deploy'],
            env=env_prod,
            capture_output=True,
            text=True,
            cwd=settings.BASE_DIR,
        )
        combined = res.stdout + res.stderr
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn('security.W004', combined)
        self.assertNotIn('security.W009', combined)
        self.assertNotIn('staticfiles.W004', combined)

        res_vals = subprocess.run(
            [
                sys.executable,
                '-c',
                'import herascend.settings as s; print(s.SECURE_HSTS_SECONDS, s.SESSION_COOKIE_HTTPONLY, s.CSRF_COOKIE_HTTPONLY, s.SESSION_COOKIE_SAMESITE, s.SECURE_CONTENT_TYPE_NOSNIFF)',
            ],
            env=env_prod,
            capture_output=True,
            text=True,
            cwd=settings.BASE_DIR,
        )
        self.assertEqual(res_vals.stdout.strip(), '3600 True True Lax True')

    def test_two_user_owner_isolation_across_all_routes(self):
        assess_a = SkillAssessment.objects.create(user=self.user_a, skill_name='SecretSkillA', self_rated_level='beginner', proficiency=50)
        rec_a = Recommendation.objects.create(user=self.user_a, title='Current Skills', description='SecretRecA', source='groq_analysis')
        rm_a = LearningRoadmap.objects.create(user=self.user_a, title='SecretRoadmapA', final_goal='Dev')
        week_a = RoadmapWeek.objects.create(roadmap=rm_a, week_number=1, title='SecretWeekA', description='Desc')
        cg_a = CareerGuidance.objects.create(user=self.user_a, summary='SecretGuidanceA')
        Bookmark.objects.create(user=self.user_a, title='SecretBookmarkA', url='https://example.com/a', source='other')
        WatchedVideo.objects.create(user=self.user_a, title='SecretVideoA', url='https://www.youtube.com/watch?v=a')

        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(reverse('assessment_edit', kwargs={'assessment_id': assess_a.id})).status_code, 404)
        self.assertEqual(self.client.post(reverse('assessment_delete', kwargs={'assessment_id': assess_a.id})).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_recommendation_batch', kwargs={'batch_id': rec_a.batch_id})).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_roadmap', kwargs={'roadmap_id': rm_a.id})).status_code, 404)
        self.assertEqual(self.client.post(reverse('toggle_roadmap_week', kwargs={'week_id': week_a.id})).status_code, 404)

        self.assertNotContains(self.client.get(reverse('recommendations'), {'batch': str(rec_a.batch_id)}), 'SecretRecA')
        self.assertNotContains(self.client.get(reverse('roadmap'), {'roadmap': rm_a.id}), 'SecretRoadmapA')
        self.assertNotContains(self.client.get(reverse('career_guidance'), {'guidance': cg_a.id}), 'SecretGuidanceA')
        self.assertNotContains(self.client.get(reverse('assessment_history')), 'SecretSkillA')
        self.assertNotContains(self.client.get(reverse('bookmarks')), 'SecretBookmarkA')
        self.assertNotContains(self.client.get(reverse('bookmarks')), 'SecretVideoA')

    def test_xss_escaping_and_unsafe_url_rejection(self):
        Recommendation.objects.create(
            user=self.user_a,
            title='Current Skills',
            description='<script>alert("xss")</script>',
            source='groq_analysis',
        )
        self.client.force_login(self.user_a)
        resp = self.client.get(reverse('recommendations'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '<script>alert("xss")</script>')
        self.assertContains(resp, '&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;')

        self.assertEqual(
            filter_allowed_links(['javascript:alert(1)', 'https://ok.example.com'], ['javascript:alert(1)', 'https://ok.example.com']),
            ['https://ok.example.com'],
        )

    def test_shared_rate_limits_on_login_register_resend_and_reset(self):
        # Login: 10 allowed, 11th returns 429
        for _ in range(10):
            r = self.client.post(reverse('login'), {'username': 'nope', 'password': 'bad'})
            self.assertEqual(r.status_code, 200)
        r_blocked = self.client.post(reverse('login'), {'username': 'nope', 'password': 'bad'})
        self.assertEqual(r_blocked.status_code, 429)
        self.assertContains(r_blocked, 'Too many login attempts', status_code=429)

        # Register: 5 allowed, 6th returns 429
        for _ in range(5):
            r = self.client.post(reverse('register'), {'username': '', 'email': 'bad'})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.post(reverse('register'), {'username': '', 'email': 'bad'}).status_code, 429)

        # Resend verification: 5 allowed, 6th returns 429
        for _ in range(5):
            r = self.client.post(reverse('resend_verification'), {'email': 'nobody@example.com'})
            self.assertIn(r.status_code, (200, 302))
        self.assertEqual(self.client.post(reverse('resend_verification'), {'email': 'nobody@example.com'}).status_code, 429)

        # Password reset: 5 allowed, 6th returns 429
        for _ in range(5):
            r = self.client.post(reverse('password_reset'), {'email': 'nobody@example.com'})
            self.assertIn(r.status_code, (200, 302))
        self.assertEqual(self.client.post(reverse('password_reset'), {'email': 'nobody@example.com'}).status_code, 429)

    def test_email_relay_script_hardening(self):
        js = (settings.BASE_DIR / 'email-relay' / 'api' / 'send.js').read_text(encoding='utf-8')
        self.assertIn('X-Content-Type-Options', js)
        self.assertIn('timingSafeEqual', js)
        self.assertIn('[\\r\\n]', js)

    def test_forged_x_forwarded_for_cannot_bypass_and_distinct_ips_isolated_and_admin_login_limited(self):
        # Attacker sends different forged left-most XFF values while Render appends the same real IP on the right
        for i in range(10):
            r = self.client.post(
                reverse('login'),
                {'username': 'nope', 'password': 'bad'},
                HTTP_X_FORWARDED_FOR=f'10.0.0.{i}, 198.51.100.42',
            )
            self.assertEqual(r.status_code, 200)

        # 11th attempt with another forged left-most IP is STILL blocked (429)
        r_blocked = self.client.post(
            reverse('login'),
            {'username': 'nope', 'password': 'bad'},
            HTTP_X_FORWARDED_FOR='203.0.113.99, 198.51.100.42',
        )
        self.assertEqual(r_blocked.status_code, 429)

        # Different user with a different real IP is NOT blocked
        r_other = self.client.post(
            reverse('login'),
            {'username': 'nope', 'password': 'bad'},
            HTTP_X_FORWARDED_FOR='198.51.100.77',
        )
        self.assertEqual(r_other.status_code, 200)

        # /admin/login/ shares the login rate limit and cannot be used to bypass it
        r_admin_blocked = self.client.post(
            '/admin/login/',
            {'username': 'admin', 'password': 'bad'},
            HTTP_X_FORWARDED_FOR='198.51.100.42',
        )
        self.assertEqual(r_admin_blocked.status_code, 429)


@override_settings(SECURE_SSL_REDIRECT=False)
class Phase3LoadScalabilityTests(TestCase):
    def test_health_endpoint_returns_200_with_zero_db_queries(self):
        with self.assertNumQueries(0):
            resp = self.client.get(reverse('health'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {'status': 'ok', 'service': 'herascend'})

    def test_gunicorn_config_and_procfile_for_render_free(self):
        proc = (settings.BASE_DIR / 'Procfile').read_text(encoding='utf-8').strip()
        self.assertEqual(proc, 'web: gunicorn herascend.wsgi --config gunicorn.conf.py')
        gconf = (settings.BASE_DIR / 'gunicorn.conf.py').read_text(encoding='utf-8')
        self.assertIn("worker_class = 'gthread'", gconf)
        self.assertIn('workers =', gconf)
        self.assertIn('threads =', gconf)
        self.assertIn('timeout =', gconf)

    def test_roadmap_and_dashboard_avoid_n_plus_one_on_weeks(self):
        user = User.objects.create_user(username='load_user', email='load@example.com', password='StrongPass123!')
        Profile.objects.create(user=user, education='BTech', interests='Python', career_goal='Dev', experience_level='beginner', email_verified=True)
        rm = LearningRoadmap.objects.create(user=user, title='Scale Plan', final_goal='Dev')
        for idx in range(1, 7):
            RoadmapWeek.objects.create(roadmap=rm, week_number=idx, title=f'Week {idx}', description='Study')

        self.client.force_login(user)
        with self.assertNumQueries(7):
            r_rm = self.client.get(reverse('roadmap'))
        self.assertEqual(r_rm.status_code, 200)

        with self.assertNumQueries(10):
            r_dash = self.client.get(reverse('dashboard'))
        self.assertEqual(r_dash.status_code, 200)

    def test_forged_x_forwarded_for_cannot_bypass_and_distinct_ips_isolated_and_admin_login_limited(self):
        # Attacker sends different forged left-most XFF values while Render appends the same real IP on the right
        for i in range(10):
            r = self.client.post(
                reverse('login'),
                {'username': 'nope', 'password': 'bad'},
                HTTP_X_FORWARDED_FOR=f'10.0.0.{i}, 198.51.100.42',
            )
            self.assertEqual(r.status_code, 200)

        # 11th attempt with another forged left-most IP is STILL blocked (429)
        r_blocked = self.client.post(
            reverse('login'),
            {'username': 'nope', 'password': 'bad'},
            HTTP_X_FORWARDED_FOR='203.0.113.99, 198.51.100.42',
        )
        self.assertEqual(r_blocked.status_code, 429)

        # Different user with a different real IP is NOT blocked
        r_other = self.client.post(
            reverse('login'),
            {'username': 'nope', 'password': 'bad'},
            HTTP_X_FORWARDED_FOR='198.51.100.77',
        )
        self.assertEqual(r_other.status_code, 200)

        # /admin/login/ shares the login rate limit and cannot be used to bypass it
        r_admin_blocked = self.client.post(
            '/admin/login/',
            {'username': 'admin', 'password': 'bad'},
            HTTP_X_FORWARDED_FOR='198.51.100.42',
        )
        self.assertEqual(r_admin_blocked.status_code, 429)
