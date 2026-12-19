import json

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework_simplejwt.tokens import RefreshToken

from .models import EyeExamination, Optometrist, Patient


@override_settings(DATABASE_ROUTERS=[])
class OptometristDashboardTests(TestCase):
    def setUp(self):
        self.optometrist = Optometrist.objects.create_user(
            phone_number='9000000001',
            name='Test Optometrist',
            password='test-password',
            role='optometrist',
        )
        self.doctor = Optometrist.objects.create_user(
            phone_number='9000000002',
            name='Test Doctor',
            password='test-password',
            role='doctor',
        )
        self.client.force_login(self.optometrist)

    def test_dashboard_links_to_patient_entry_and_existing_doctors(self):
        response = self.client.get(reverse('optometrist_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('new_examination_page'))
        self.assertContains(response, f'href="{reverse("optometrist_patients")}"')
        self.assertContains(response, f'href="{reverse("optometrist_doctors")}"')
        self.assertContains(response, 'Recent Examinations')
        self.assertContains(response, 'Quick Actions')
        self.assertNotContains(response, 'Dr. Test Doctor')
        self.assertNotContains(response, 'System Settings')
        self.assertEqual(response.context['total_patients'], 0)
        self.assertEqual(response.context['active_examinations'], 0)

    def test_hamburger_navigation_is_available_across_optometrist_pages(self):
        for page in (
            'optometrist_dashboard',
            'optometrist_patients',
            'optometrist_doctors',
            'new_examination_page',
            'cmp_record_page',
        ):
            with self.subTest(page=page):
                response = self.client.get(reverse(page))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'class="ns-sidebar"')
                self.assertContains(response, 'id="nsMenuToggle"')
                self.assertContains(response, 'aria-controls="nsSidebar"')
                self.assertContains(response, 'My Patients')
                self.assertContains(response, 'Doctors')
                self.assertContains(response, 'id="nsLogout"')
                self.assertNotContains(response, 'data-leave-confirm')

    def test_landing_page_shows_eye_sphere_social_links_without_tagline(self):
        response = self.client.get(reverse('landing_page'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'aria-label="EyeSphere social media"')
        self.assertContains(response, 'aria-label="EyeSphere on Facebook"')
        self.assertContains(response, 'https://example.com/replace-with-eyesphere-facebook')
        self.assertContains(response, 'NetraScreen by EyeSphere')
        self.assertNotContains(response, 'VISION BEYOND LIMIT')

    def test_patients_page_shows_each_patient_once_with_latest_examination(self):
        patient = Patient.objects.create(
            name='Directory Patient',
            age=32,
            gender='female',
            phone_number='9000000003',
        )
        EyeExamination.objects.create(
            patient=patient,
            optometrist=self.optometrist,
            consultant=self.doctor,
        )
        EyeExamination.objects.create(
            patient=patient,
            optometrist=self.optometrist,
        )

        response = self.client.get(reverse('optometrist_patients'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_patients'], 1)
        self.assertContains(response, 'Directory Patient')
        self.assertContains(response, '9000000003')
        self.assertNotContains(response, 'Available Doctors')

    def test_doctors_page_is_a_separate_directory(self):
        response = self.client.get(reverse('optometrist_doctors'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_doctors'], 1)
        self.assertContains(response, 'Dr. Test Doctor')
        self.assertContains(response, 'Refer a patient')
        self.assertNotContains(response, 'Patient Directory')

    def test_optometrist_logout_clears_session(self):
        response = self.client.post(reverse('optometrist_logout'))

        self.assertRedirects(response, reverse('landing_page'))
        dashboard_response = self.client.get(reverse('optometrist_dashboard'))
        self.assertRedirects(
            dashboard_response,
            f'{reverse("optometrist_login_page")}?next={reverse("optometrist_dashboard")}',
            fetch_redirect_response=False,
        )
        landing_response = self.client.get(reverse('landing_page'))
        self.assertNotContains(landing_response, 'class="ns-sidebar"')

    def test_new_examination_form_is_reachable_and_lists_doctors(self):
        response = self.client.get(reverse('new_examination_page'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="name"')
        self.assertContains(response, 'name="consultant_id"')
        self.assertContains(response, 'Dr. Test Doctor')

    def test_access_token_can_be_refreshed(self):
        refresh = RefreshToken.for_user(self.optometrist)

        response = self.client.post(
            reverse('token_refresh'),
            data=json.dumps({'refresh': str(refresh)}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('access', response.json())

    def test_optometrist_can_submit_full_report_to_selected_doctor(self):
        response = self.client.post(
            reverse('create_exam_api'),
            data=json.dumps({
                'name': 'Report Patient',
                'age': 30,
                'gender': 'female',
                'phone_number': '9000000003',
                'address': 'Test address',
                'consultant_id': self.doctor.pk,
                'chief_complaints': 'Blurred vision',
                'family_history_eye_disease': 'Glaucoma',
                'ar_dv_sph_re': '-1.25',
                'pog_nv_sph_le': '0.50',
                'lens_re': 'Clear',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(self.optometrist).access_token}',
        )

        self.assertEqual(response.status_code, 201, response.content)
        patient = Patient.objects.get(phone_number='9000000003')
        exam = EyeExamination.objects.get(patient=patient)
        self.assertEqual(exam.optometrist, self.optometrist)
        self.assertEqual(exam.consultant, self.doctor)
        self.assertEqual(exam.chief_complaints, 'Blurred vision')
        self.assertEqual(exam.family_history_eye_disease, 'Glaucoma')
        self.assertEqual(exam.ar_dv_sph_re, '-1.25')
        self.assertEqual(exam.pog_nv_sph_le, '0.50')
        self.assertEqual(exam.lens_re, 'Clear')

        self.client.force_login(self.doctor)
        dashboard_response = self.client.get(reverse('doctor_dashboard'))
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertContains(dashboard_response, 'Report Patient')

        consultation_response = self.client.get(
            reverse('doctor_consult_entry', args=[exam.pk])
        )
        self.assertEqual(consultation_response.status_code, 200)
        self.assertContains(consultation_response, 'Blurred vision')
        self.assertContains(consultation_response, 'Glaucoma')
