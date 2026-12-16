from django.urls import path
from .views import (
    RegisterOptometrist, LoginOptometrist, LogoutOptometrist, OptometristListView, OptometristDetailView,
    OptometristDashboardPageView, OptometristPatientsPageView, OptometristDoctorsPageView,
    LandingPageView, CorporateCampQRView, CorporateEnquiryAPIView,
    EyeExaminationCreateAPIView, NewExaminationPageView,
    EyeExaminationDetailView, ExaminationByPhoneView, PatientHistoryAPIView, PatientInfoByPhoneView,
    OptometristProfileUpdateAPIView, CorporatePatientsAPIView,
    CMPRecordPageView, CMPRecordCreateAPIView, CMPHistoryByPhoneView
)

from django.views.generic import TemplateView

urlpatterns = [
    # API endpoints
    path('api/register/', RegisterOptometrist.as_view(), name='register_api'),
    path('api/login/', LoginOptometrist.as_view(), name='optometrist_login_page'),
    path('logout/', LogoutOptometrist.as_view(), name='optometrist_logout'),
    path('api/list/', OptometristListView.as_view(), name='list_api'),
    path('api/<int:pk>/', OptometristDetailView.as_view(), name='detail_api'),
    path('api/profile/update/', OptometristProfileUpdateAPIView.as_view(), name='update_profile_api'),
    path('api/corporate-patients/', CorporatePatientsAPIView.as_view(), name='corporate_patients_api'),
    path('api/exams/create/', EyeExaminationCreateAPIView.as_view(), name='create_exam_api'),
    path('api/exams/<int:pk>/', EyeExaminationDetailView.as_view(), name='exam_detail_api'),
    path('api/exams/by-phone/<str:phone_number>/', ExaminationByPhoneView.as_view(), name='exam_by_phone_api'),
    path('api/patient-history/<str:phone_number>/', PatientHistoryAPIView.as_view(), name='patient_history_api'),
    path('api/patient-info/<str:phone_number>/', PatientInfoByPhoneView.as_view(), name='patient_info_api'),
    path('api/cmp/create/', CMPRecordCreateAPIView.as_view(), name='cmp_create_api'),
    path('api/cmp/history/<str:phone_number>/', CMPHistoryByPhoneView.as_view(), name='cmp_history_api'),

    # Template pages
    path('', LandingPageView.as_view(), name='landing_page'),
    path('corporate/camp-registration-qr.png', CorporateCampQRView.as_view(), name='corporate_camp_qr'),
    path('corporate/enquiry/', CorporateEnquiryAPIView.as_view(), name='corporate_enquiry_api'),
    path('dashboard/', OptometristDashboardPageView.as_view(), name='optometrist_dashboard'),
    path('patients/', OptometristPatientsPageView.as_view(), name='optometrist_patients'),
    path('doctors/', OptometristDoctorsPageView.as_view(), name='optometrist_doctors'),
    path('new-examination/', NewExaminationPageView.as_view(), name='new_examination_page'),
    path('cmp/new/', CMPRecordPageView.as_view(), name='cmp_record_page'),
    path('privacy-policy/', TemplateView.as_view(template_name='optometrist/privacy_policy.html'), name='privacy_policy'),
    path('corporate-terms/', TemplateView.as_view(template_name='optometrist/corporate_terms.html'), name='corporate_terms'),
    path('terms/', TemplateView.as_view(template_name='optometrist/terms.html'), name='terms_of_service'),
]
