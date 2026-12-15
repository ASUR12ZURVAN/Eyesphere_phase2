from django.urls import path
from .views import (
    RegisterPatient, LoginPatient, PatientDashboardView,
    VisionTestView, ColorBlindTestView, OSDITestView, BlinkTestView,
    SaveScreeningResultView, GetScreeningResultsView, PatientLogoutView, RequestOnlineSessionView,
    DownloadScreeningPDFView, DownloadExamPDFView, UpdateRetentionTimeView,
    UpdatePatientProfileView, RedeemServiceView, GetOptometristsView, BookHomeTestView, GetPatientProfileView,
    SubmitPatientQueryView, RequestOTPView, ResetPasswordView, RequestChangePasswordOTPView, ChangePasswordView,
    AppointmentBookingView,
    PatientOnboardingView, OnboardPatientApiView, PatientSessionJoinView
)
from .views import PatientRegistrationQRView, PatientRegistrationView

urlpatterns = [
    # Template pages
    path('', PatientDashboardView.as_view(), name='patient_dashboard'),
    path('onboard/', PatientOnboardingView.as_view(), name='patient_onboarding'),
    path('register/', PatientRegistrationView.as_view(), name='patient_registration'),
    path('register/qr.png', PatientRegistrationQRView.as_view(), name='patient_registration_qr'),
    path('api/login/', LoginPatient.as_view(), name='patient_login_page'),
    path('api/register/', RegisterPatient.as_view(), name='patient_register_page'),
    path('logout/', PatientLogoutView.as_view(), name='patient_logout'),

    # Screening test pages
    path('screening/vision/', VisionTestView.as_view(), name='patient_vision_test'),
    path('screening/colorblind/', ColorBlindTestView.as_view(), name='patient_colorblind_test'),
    path('screening/osdi/', OSDITestView.as_view(), name='patient_osdi_test'),
    path('screening/blink/', BlinkTestView.as_view(), name='patient_blink_test'),

    # API endpoints
    path('api/onboard/', OnboardPatientApiView.as_view(), name='api_onboard_patient'),
    path('api/save-screening-result/', SaveScreeningResultView.as_view(), name='save_screening_result'),
    path('api/screening-results/', GetScreeningResultsView.as_view(), name='get_screening_results'),
    path('api/request-session/', RequestOnlineSessionView.as_view(), name='request_online_session'),
    path('sessions/<int:pk>/join/', PatientSessionJoinView.as_view(), name='patient_session_join'),
    path('api/update-retention/', UpdateRetentionTimeView.as_view(), name='update_retention_time'),
    
    # PDF downloads
    path('pdf/screening/<int:pk>/', DownloadScreeningPDFView.as_view(), name='download_screening_pdf'),
    path('pdf/exam/<int:pk>/', DownloadExamPDFView.as_view(), name='download_exam_pdf'),
    path('api/update-profile/', UpdatePatientProfileView.as_view(), name='update_patient_profile'),
    path('api/redeem-service/', RedeemServiceView.as_view(), name='redeem_service'),
    path('api/get-optometrists/', GetOptometristsView.as_view(), name='get_optometrists'),
    path('api/book-home-test/', BookHomeTestView.as_view(), name='book_home_test'),
    path('api/get-profile/', GetPatientProfileView.as_view(), name='get_patient_profile_api'),
    path('api/submit-query/', SubmitPatientQueryView.as_view(), name='submit_patient_query'),
    path('api/bookings/', AppointmentBookingView.as_view(), name='patient_bookings'),
    path('api/request-otp/', RequestOTPView.as_view(), name='request_otp'),
    path('api/reset-password/', ResetPasswordView.as_view(), name='reset_password'),
    path('api/request-change-password-otp/', RequestChangePasswordOTPView.as_view(), name='request_change_password_otp'),
    path('api/change-password/', ChangePasswordView.as_view(), name='change_password'),
]
