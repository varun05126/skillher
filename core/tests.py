import json
import os
import subprocess
import sys
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth.models import AnonymousUser, User
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Profile, Recommendation, SkillAssessment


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
                'steps': [
                    {
                        'title': 'Python Basics',
                        'description': 'Learn syntax and data structures',
                        'estimated_time': '2 weeks',
                        'resources': ['Docs'],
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
        self.assertContains(resp, 'Refresh Roadmap')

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

        self.assertEqual(
            (settings.BASE_DIR / 'Procfile').read_text(encoding='utf-8').strip(),
            'web: gunicorn herascend.wsgi',
        )
