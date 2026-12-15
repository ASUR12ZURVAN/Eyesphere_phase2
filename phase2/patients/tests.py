from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from unittest.mock import MagicMock, patch

from rest_framework.test import APITestCase

from optometrist.models import Optometrist, Patient
from patients.models import OnlineSessionRequest, ScreeningTestResult
from phase2.google_calendar_utils import create_meet_event


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PatientRegistrationPageTests(TestCase):
    def setUp(self):
        self.url = reverse('patient_registration')
        self.data = {
            'name': 'Registration Patient',
            'date_of_birth': '1990-04-15',
            'gender': 'female',
            'phone_number': '+1 (415) 555-0134',
            'email': 'new.patient@example.com',
            'address': '42 Sample Road',
            'diabetes': 'true',
        }

    def test_registration_creates_account_and_emails_generated_credentials(self):
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['registration_complete'])
        self.assertEqual(response['Cache-Control'], 'no-store')

        user = Optometrist.objects.get(phone_number='+14155550134')
        patient = Patient.objects.get(phone_number='+14155550134')
        self.assertEqual(user.role, 'patient')
        self.assertTrue(user.check_password(response.context['password']))
        self.assertEqual(patient.patient_account_id, '+14155550134')
        self.assertEqual(patient.date_of_birth.isoformat(), '1990-04-15')
        self.assertTrue(patient.diabetes)

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('+14155550134', mail.outbox[0].body)
        self.assertIn(response.context['password'], mail.outbox[0].body)

    def test_rejects_duplicate_phone_number(self):
        Optometrist.objects.create_user(
            phone_number='+14155550134',
            name='Existing Patient',
            password='existing-password',
            role='patient',
        )

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'already registered', status_code=400)
        self.assertEqual(Patient.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_registration_page_provides_a_scannable_png_qr_code(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('patient_registration_qr'))

        with patch('patients.views.qrcode.make', wraps=__import__('qrcode').make) as make_qr:
            qr_response = self.client.get(reverse('patient_registration_qr'))

        make_qr.assert_called_once_with('https://eyesphere-phase2.onrender.com/patient/register/')
        self.assertEqual(qr_response.status_code, 200)
        self.assertEqual(qr_response['Content-Type'], 'image/png')
        self.assertTrue(qr_response.content.startswith(b'\x89PNG\r\n\x1a\n'))


class AppointmentBookingApiTests(APITestCase):
    def setUp(self):
        self.user = Optometrist.objects.create_user(
            phone_number='9990001113',
            name='Booking Patient',
            password='test-pass-123',
            role='patient',
        )
        self.client.force_authenticate(user=self.user)
        self.url = '/patient/api/bookings/'

    def test_create_and_list_booking(self):
        response = self.client.post(self.url, {
            'date': '08,09,2026',
            'time': '14:30',
            'tests': {'Vision Test': 250, 'Dry Eye': 125.5},
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['booking']['total_price'], '375.50')

        listing = self.client.get(self.url)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data['bookings']), 1)

    def test_rejects_non_dd_mm_yyyy_date(self):
        response = self.client.post(self.url, {
            'date': '2026-09-08',
            'time': '14:30',
            'tests': {'Vision Test': 250},
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('dd,mm,yyyy', response.data['error'])


class ScreeningResultsApiTests(APITestCase):
    def setUp(self):
        self.user = Optometrist.objects.create_user(
            phone_number='9990001114',
            name='Screening Patient',
            password='test-pass-123',
            role='patient',
        )
        self.client.force_authenticate(user=self.user)
        self.url = '/patient/api/screening-results/'

    def test_gets_only_authenticated_patient_results(self):
        ScreeningTestResult.objects.create(
            user=self.user,
            test_type='vision',
            result_data={'left_eye': '20/20', 'right_eye': '20/25'},
            score='L:20/20 R:20/25',
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['result'], {
            'left_eye': '20/20',
            'right_eye': '20/25',
        })

    def test_filters_by_test_type(self):
        ScreeningTestResult.objects.create(user=self.user, test_type='vision', score='20/20')
        ScreeningTestResult.objects.create(user=self.user, test_type='blink', score='18')

        response = self.client.get(f'{self.url}?test_type=blink')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['test_type'], 'blink')

    def test_returns_direct_score_for_non_vision_results(self):
        ScreeningTestResult.objects.create(
            user=self.user,
            test_type='dryeye',
            result_data={'osdi_score': 12, 'severity': 'Normal'},
            score='OSDI: 12/100 - Normal',
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['results'][0]['result'], {
            'score': 'OSDI: 12/100 - Normal',
        })


@override_settings(SECURE_SSL_REDIRECT=False)
class OnlineSessionRequestApiTests(APITestCase):
    def setUp(self):
        self.user = Optometrist.objects.create_user(
            phone_number='9990001115',
            name='Session Request Patient',
            password='test-pass-123',
            role='patient',
        )
        self.client.force_authenticate(user=self.user)
        self.url = '/patient/api/request-session/'

    def test_creates_request_when_authenticated_user_was_loaded_from_replica(self):
        self.user._state.db = 'read_replica'

        response = self.client.post(self.url, {}, format='json', secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'success')
        session_request = OnlineSessionRequest.objects.using('default').get(
            user_id=self.user.pk
        )
        self.assertEqual(session_request.status, 'pending')

    def test_only_patient_accounts_can_request_sessions(self):
        doctor = Optometrist.objects.create_user(
            phone_number='9990001116',
            name='Session Doctor',
            password='test-pass-123',
            role='doctor',
        )
        self.client.force_authenticate(user=doctor)

        response = self.client.post(self.url, {}, format='json')

        self.assertEqual(response.status_code, 403)
        self.assertEqual(OnlineSessionRequest.objects.count(), 0)

    def test_patient_cannot_create_duplicate_pending_requests(self):
        OnlineSessionRequest.objects.create(user=self.user)

        response = self.client.post(self.url, {}, format='json')

        self.assertEqual(response.status_code, 409)
        self.assertEqual(OnlineSessionRequest.objects.filter(user=self.user).count(), 1)


@override_settings(SECURE_SSL_REDIRECT=False)
class PatientSessionRequestCsrfTests(TestCase):
    def setUp(self):
        self.user = Optometrist.objects.create_user(
            phone_number='9990001124',
            name='CSRF Patient',
            password='test-pass-123',
            role='patient',
        )
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.url = reverse('request_online_session')

    def test_request_requires_csrf_token_and_accepts_dashboard_token(self):
        response = self.client.post(
            self.url,
            data='{}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 403)

        dashboard = self.client.get(reverse('patient_dashboard'))
        self.assertEqual(dashboard.status_code, 200)
        csrf_token = self.client.cookies['csrftoken'].value
        response = self.client.post(
            self.url,
            data='{}',
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(OnlineSessionRequest.objects.filter(user=self.user).count(), 1)


@override_settings(SECURE_SSL_REDIRECT=False)
class PatientSessionJoinViewTests(TestCase):
    def setUp(self):
        self.patient = Optometrist.objects.create_user(
            phone_number='9990001117',
            name='Video Patient',
            password='test-pass-123',
            role='patient',
        )
        self.other_patient = Optometrist.objects.create_user(
            phone_number='9990001118',
            name='Other Patient',
            password='test-pass-123',
            role='patient',
        )
        self.session = OnlineSessionRequest.objects.create(
            user=self.patient,
            status='approved',
            scheduled_time=timezone.now() + timedelta(days=1),
            meet_link='https://meet.google.com/private-room',
        )
        self.url = reverse('patient_session_join', args=[self.session.pk])

    def test_patient_must_be_logged_in_and_own_the_session(self):
        self.assertRedirects(
            self.client.get(self.url),
            f'{reverse("patient_login_page")}?next={self.url}',
            fetch_redirect_response=False,
        )

        self.client.force_login(self.other_patient)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_patient_join_route_redirects_to_their_meeting_without_caching(self):
        self.client.force_login(self.patient)

        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            'https://meet.google.com/private-room',
            fetch_redirect_response=False,
        )
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(response['Referrer-Policy'], 'no-referrer')

    def test_patient_dashboard_shows_reminder_without_rendering_the_raw_meet_url(self):
        self.client.force_login(self.patient)

        response = self.client.get(reverse('patient_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('patient_session_join', args=[self.session.pk]))
        self.assertNotContains(response, 'https://meet.google.com/private-room')


@override_settings(SECURE_SSL_REDIRECT=False)
class DoctorScheduleSessionApiTests(APITestCase):
    def setUp(self):
        self.doctor = Optometrist.objects.create_user(
            phone_number='9990001119',
            name='Scheduling Doctor',
            password='test-pass-123',
            email='doctor@example.com',
            role='doctor',
        )
        self.patient = Optometrist.objects.create_user(
            phone_number='9990001120',
            name='Scheduled Patient',
            password='test-pass-123',
            email='patient@example.com',
            role='patient',
        )
        self.session = OnlineSessionRequest.objects.create(user=self.patient)
        self.client.force_authenticate(user=self.doctor)
        self.url = reverse('schedule_online_session', args=[self.session.pk])

    @patch('doctors.views.create_meet_event', return_value=('https://meet.google.com/abc-defg-hij', None))
    def test_schedules_session_for_patient_and_invites_both_participants(self, create_meet_event):
        scheduled_time = (timezone.now() + timedelta(days=2)).replace(microsecond=0)

        response = self.client.post(
            self.url,
            {'scheduled_time': scheduled_time.isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'success')
        self.assertNotIn('meet_link', response.data)
        create_meet_event.assert_called_once()
        self.assertEqual(
            create_meet_event.call_args.kwargs['attendees'],
            ['patient@example.com', 'doctor@example.com'],
        )
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, 'approved')
        self.assertEqual(self.session.doctor, self.doctor)
        self.assertEqual(self.session.meet_link, 'https://meet.google.com/abc-defg-hij')

    @patch('doctors.views.create_meet_event')
    def test_rejects_past_appointments_without_creating_a_meeting(self, create_meet_event):
        response = self.client.post(
            self.url,
            {'scheduled_time': (timezone.now() - timedelta(minutes=5)).isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        create_meet_event.assert_not_called()
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, 'pending')

    @patch('doctors.views.create_meet_event')
    def test_does_not_reschedule_a_request_already_claimed_by_a_doctor(self, create_meet_event):
        self.session.status = 'approved'
        self.session.doctor = self.doctor
        self.session.save(update_fields=['status', 'doctor'])

        response = self.client.post(
            self.url,
            {'scheduled_time': (timezone.now() + timedelta(days=1)).isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 404)
        create_meet_event.assert_not_called()

    @patch('doctors.views.create_meet_event')
    def test_requires_patient_registered_email(self, create_meet_event):
        self.patient.email = None
        self.patient.save(update_fields=['email'])

        response = self.client.post(
            self.url,
            {'scheduled_time': (timezone.now() + timedelta(days=1)).isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        create_meet_event.assert_not_called()

    @patch('doctors.views.create_meet_event')
    def test_requires_doctor_registered_email(self, create_meet_event):
        self.doctor.email = None
        self.doctor.save(update_fields=['email'])

        response = self.client.post(
            self.url,
            {'scheduled_time': (timezone.now() + timedelta(days=1)).isoformat()},
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        create_meet_event.assert_not_called()


@override_settings(SECURE_SSL_REDIRECT=False)
class DoctorSessionJoinViewTests(TestCase):
    def setUp(self):
        self.patient = Optometrist.objects.create_user(
            phone_number='9990001121',
            name='Doctor Join Patient',
            password='test-pass-123',
            role='patient',
        )
        self.doctor = Optometrist.objects.create_user(
            phone_number='9990001122',
            name='Assigned Doctor',
            password='test-pass-123',
            role='doctor',
        )
        self.other_doctor = Optometrist.objects.create_user(
            phone_number='9990001123',
            name='Other Doctor',
            password='test-pass-123',
            role='doctor',
        )
        self.session = OnlineSessionRequest.objects.create(
            user=self.patient,
            doctor=self.doctor,
            status='approved',
            meet_link='https://meet.google.com/doctor-room',
        )
        self.url = reverse('doctor_session_join', args=[self.session.pk])

    def test_only_the_scheduled_doctor_can_join(self):
        self.client.force_login(self.other_doctor)
        self.assertEqual(self.client.get(self.url).status_code, 404)

        self.client.force_login(self.doctor)
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            'https://meet.google.com/doctor-room',
            fetch_redirect_response=False,
        )
        self.assertEqual(response['Cache-Control'], 'no-store')

    def test_doctor_dashboard_links_to_session_join_route_without_rendering_raw_url(self):
        self.client.force_login(self.doctor)

        response = self.client.get(reverse('doctor_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.url)
        self.assertNotContains(response, 'https://meet.google.com/doctor-room')


class GoogleMeetEventTests(TestCase):
    @patch('phase2.google_calendar_utils.get_meet_service')
    @patch('phase2.google_calendar_utils.get_calendar_service')
    def test_creates_restricted_meeting_with_invited_members_and_calendar_reminders(
        self,
        get_calendar_service,
        get_meet_service,
    ):
        calendar_service = MagicMock()
        get_calendar_service.return_value = calendar_service
        meet_service = MagicMock()
        meet_service.spaces.return_value.create.return_value.execute.return_value = {
            'name': 'spaces/restricted-space',
            'meetingUri': 'https://meet.google.com/abc-defg-hij',
            'config': {'accessType': 'RESTRICTED'},
        }
        get_meet_service.return_value = meet_service

        meet_link, error = create_meet_event(
            timezone.now() + timedelta(days=1),
            attendees=['patient@example.com', 'doctor@example.com'],
        )

        self.assertIsNone(error)
        self.assertEqual(meet_link, 'https://meet.google.com/abc-defg-hij')
        create_space = meet_service.spaces.return_value.create
        self.assertEqual(
            create_space.call_args.kwargs['body'],
            {'config': {'accessType': 'RESTRICTED'}},
        )
        member_create = meet_service.spaces.return_value.members.return_value.create
        self.assertEqual(member_create.call_count, 2)
        self.assertEqual(
            [call.kwargs['body'] for call in member_create.call_args_list],
            [{'email': 'patient@example.com'}, {'email': 'doctor@example.com'}],
        )

        insert = calendar_service.events.return_value.insert
        event = insert.call_args.kwargs['body']
        self.assertEqual(
            event['attendees'],
            [{'email': 'patient@example.com'}, {'email': 'doctor@example.com'}],
        )
        self.assertFalse(event['guestsCanInviteOthers'])
        self.assertFalse(event['guestsCanModify'])
        self.assertFalse(event['guestsCanSeeOtherGuests'])
        self.assertEqual(len(event['reminders']['overrides']), 2)
        self.assertEqual(insert.call_args.kwargs['sendUpdates'], 'all')
        self.assertNotIn('conferenceData', event)

    @patch('phase2.google_calendar_utils.get_meet_service')
    @patch('phase2.google_calendar_utils.get_calendar_service')
    def test_does_not_schedule_when_restricted_meet_access_was_not_applied(
        self,
        get_calendar_service,
        get_meet_service,
    ):
        calendar_service = MagicMock()
        get_calendar_service.return_value = calendar_service
        meet_service = MagicMock()
        meet_service.spaces.return_value.create.return_value.execute.return_value = {
            'name': 'spaces/open-space',
            'meetingUri': 'https://meet.google.com/open-room',
            'config': {'accessType': 'OPEN'},
        }
        get_meet_service.return_value = meet_service

        meet_link, error = create_meet_event(
            timezone.now() + timedelta(days=1),
            attendees=['patient@example.com'],
        )

        self.assertIsNone(meet_link)
        self.assertIn('restricted access', error)
        calendar_service.events.return_value.insert.assert_not_called()
