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
        self.assertContains(response, 'Dr. Test Doctor')
        self.assertNotContains(response, 'System Settings')
        self.assertEqual(response.context['total_patients'], 0)
        self.assertEqual(response.context['active_examinations'], 0)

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
