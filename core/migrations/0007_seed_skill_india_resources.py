from datetime import date

from django.db import migrations


INITIAL_RESOURCES = [
    {
        'title': 'Skill India Digital Hub (SIDH)',
        'organization': 'NSDC / Ministry of Skill Development and Entrepreneurship',
        'resource_type': 'portal',
        'category': 'digital skills, vocational, it, entrepreneurship, courses, schemes',
        'description': (
            'Official Government of India digital platform for NSQF-aligned online and offline '
            'skill courses, PMKVY schemes, and verifiable skill credentials.'
        ),
        'official_url': 'https://www.skillindiadigital.gov.in/',
        'last_verified': date(2026, 12, 12),
    },
    {
        'title': 'National Skill Development Corporation (NSDC)',
        'organization': 'NSDC',
        'resource_type': 'portal',
        'category': 'skill development, sector skill councils, pmkvy, vocational, training',
        'description': (
            'Official NSDC portal covering Sector Skill Councils, training partners, '
            'PMKVY, PM-NAPS, and national skilling initiatives across India.'
        ),
        'official_url': 'https://nsdcindia.org/',
        'last_verified': date(2026, 12, 12),
    },
    {
        'title': 'Ministry of Skill Development and Entrepreneurship (MSDE)',
        'organization': 'Government of India (MSDE)',
        'resource_type': 'scheme',
        'category': 'pmkvy, jss, iti, entrepreneurship, women empowerment, schemes',
        'description': (
            'Official ministry portal detailing national skill development schemes including '
            'PMKVY, Jan Shikshan Sansthan (JSS), and ITI training programs.'
        ),
        'official_url': 'https://www.msde.gov.in/',
        'last_verified': date(2026, 12, 12),
    },
    {
        'title': 'FutureSkills Prime',
        'organization': 'MeitY & NASSCOM',
        'resource_type': 'course',
        'category': 'python, ai, machine learning, data science, cloud, cybersecurity, web, software',
        'description': (
            'Government of India and NASSCOM digital skilling ecosystem offering courses in '
            'AI, Data Science, Cloud Computing, Cybersecurity, and emerging technologies.'
        ),
        'official_url': 'https://www.futureskillsprime.in/',
        'last_verified': date(2026, 12, 12),
    },
    {
        'title': 'SWAYAM Free Online Courses',
        'organization': 'Ministry of Education, Government of India',
        'resource_type': 'course',
        'category': 'python, programming, communication, management, finance, design, data, engineering',
        'description': (
            'National MOOC platform offering free online courses from IITs, IIMs, and central '
            'universities across technology, management, communication, and humanities.'
        ),
        'official_url': 'https://swayam.gov.in/',
        'last_verified': date(2026, 12, 12),
    },
    {
        'title': 'National Apprenticeship Promotion Scheme (NAPS)',
        'organization': 'Government of India (MSDE / DGT)',
        'resource_type': 'scheme',
        'category': 'apprenticeship, internship, industry training, career, vocational, engineering',
        'description': (
            'Official apprenticeship portal connecting learners with paid on-the-job industry '
            'apprenticeship opportunities across India.'
        ),
        'official_url': 'https://www.apprenticeshipindia.gov.in/',
        'last_verified': date(2026, 12, 12),
    },
]


def seed_resources(apps, schema_editor):
    SkillIndiaResource = apps.get_model('core', 'SkillIndiaResource')
    for item in INITIAL_RESOURCES:
        SkillIndiaResource.objects.update_or_create(
            official_url=item['official_url'],
            defaults={
                'title': item['title'],
                'organization': item['organization'],
                'resource_type': item['resource_type'],
                'category': item['category'],
                'description': item['description'],
                'last_verified': item['last_verified'],
                'is_active': True,
            },
        )


def unseed_resources(apps, schema_editor):
    SkillIndiaResource = apps.get_model('core', 'SkillIndiaResource')
    urls = [item['official_url'] for item in INITIAL_RESOURCES]
    SkillIndiaResource.objects.filter(official_url__in=urls).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_skillindiaresource_resourcecache'),
    ]

    operations = [
        migrations.RunPython(seed_resources, unseed_resources),
    ]
