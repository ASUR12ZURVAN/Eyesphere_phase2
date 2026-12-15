import os
import sys
import django
import random
import string
import uuid
from pathlib import Path

# Setup Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'phase2.settings')
django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from optometrist.models import Patient

User = get_user_model()

# Adjust this value to control how many synthetic patient records are created.
PATIENT_RECORD_COUNT = 15
MAX_PATIENT_RECORDS = 500


def require_local_sqlite_database():
    database = settings.DATABASES['default']
    if database.get('ENGINE') != 'django.db.backends.sqlite3':
        raise RuntimeError(
            'Refusing to populate data: this script only supports local SQLite.'
        )

    database_name = database.get('NAME')
    if not database_name or database_name == ':memory:':
        raise RuntimeError(
            'Refusing to populate data: expected a project-local SQLite file.'
        )

    try:
        Path(database_name).resolve().relative_to(Path(settings.BASE_DIR).resolve())
    except ValueError as error:
        raise RuntimeError(
            'Refusing to populate data: SQLite database must be inside the project.'
        ) from error


def generate_random_phone():
    return ''.join(random.choices(string.digits, k=10))


def populate_data():
    require_local_sqlite_database()
    if (
        not isinstance(PATIENT_RECORD_COUNT, int)
        or PATIENT_RECORD_COUNT < 0
        or PATIENT_RECORD_COUNT > MAX_PATIENT_RECORDS
    ):
        raise ValueError(
            f'PATIENT_RECORD_COUNT must be between 0 and {MAX_PATIENT_RECORDS}.'
        )

    companies = ["Google", "Microsoft", "Meta", "Amazon", "Apple"]
    test_credentials = []

    # 1. Create or update Optometrists
    optometrists_data = [
        {"name": "Dr. Rahul Sharma", "phone": "9876543210", "companies": "Google,Microsoft,Meta"},
        {"name": "Dr. Anjali Verma", "phone": "8765432109", "companies": "Amazon,Apple,Google"}
    ]

    for opto in optometrists_data:
        user, created = User.objects.get_or_create(
            phone_number=opto['phone'],
            defaults={
                'name': opto['name'],
                'role': 'optometrist',
                'assigned_companies': opto['companies']
            }
        )
        password = "Password@123"
        user.set_password(password)
        user.is_active = True
        user.save()
        test_credentials.append(
            f"Optometrist: {opto['name']} | Phone: {opto['phone']} | Password: {password}"
        )

    # 2. Create the requested number of Corporate Patients
    run_id = uuid.uuid4().hex
    for i in range(1, PATIENT_RECORD_COUNT + 1):
        name = f"Patient {run_id[:8]}-{i}"
        phone = generate_random_phone()
        while User.objects.filter(phone_number=phone).exists():
            phone = generate_random_phone()

        company = random.choice(companies)
        password = "PatientPass123"
        email = f"qa.{run_id}.{i}@example.test"

        with transaction.atomic():
            user = User.objects.create_user(
                phone_number=phone,
                name=name,
                password=password,
                role='patient',
                email=email,
            )
            user.is_active = True
            user.save(update_fields=['is_active'])

            Patient.objects.create(
                name=name,
                phone_number=phone,
                age=random.randint(20, 60),
                gender=random.choice(['male', 'female']),
                login_type='corporate',
                company_name=company,
                designation=random.choice(
                    ['Software Engineer', 'Manager', 'Analyst', 'HR']
                ),
                email=email,
            )

        test_credentials.append(
            f"Patient ({company}): {name} | Phone: {phone} | Password: {password}"
        )

    # Write credentials to file
    credentials_file = 'test_credentials.txt'
    with open(credentials_file, 'w') as f:
        f.write("\n".join(test_credentials))

    print(
        f"Successfully created or updated 2 optometrists and "
        f"{PATIENT_RECORD_COUNT} corporate patients."
    )
    print(f"Credentials saved to {credentials_file}")


if __name__ == "__main__":
    populate_data()
