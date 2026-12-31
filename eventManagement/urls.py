"""
URL configuration for eventManagement project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework import routers
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    CreateOrderView,
    DownloadInvoice,
    EventCancelView,
    EventPublishView,
    EventRegistrationsView,
    PaymentListView,
    Register,
    VerifyPaymentView,
    current_user_api,
    listcategories,
    listevent,
    modifyevent,
    myevent,
    user_api,
)

routr = routers.DefaultRouter()
routr.register('registration', Register, basename='record')

urlpatterns = [
    path('admin/', admin.site.urls),

    # Users
    path('user/me/', current_user_api.as_view()),
    path('user/', user_api.as_view()),
    path('user/<int:pk>/', user_api.as_view()),

    # Categories & Events
    path('categories/', listcategories.as_view()),
    path('list/event/', listevent.as_view()),
    path('list/event/<slug:slug>/cancel/', EventCancelView.as_view()),
    path('list/event/<slug:slug>/publish/', EventPublishView.as_view()),
    path('list/event/<slug:slug>/registrations/', EventRegistrationsView.as_view()),
    path('list/event/<slug:slug>/', modifyevent.as_view()),
    path('my-events/', myevent.as_view()),

    # Registrations
    path('', include(routr.urls)),

    # Auth (both /auth/tokenrefresh/ and /auth/token/refresh/ supported)
    path('auth/token/', TokenObtainPairView.as_view()),
    path('auth/tokenrefresh/', TokenRefreshView.as_view()),
    path('auth/token/refresh/', TokenRefreshView.as_view()),

    # Invoices & Payments
    path('generatePdf/<int:invoice_id>', DownloadInvoice.as_view()),
    path('payments/', PaymentListView.as_view()),
    path('create-order/', CreateOrderView.as_view()),
    path('verify-payment/', VerifyPaymentView.as_view()),
]

urlpatterns += static(
    settings.MEDIA_URL,
    document_root=settings.MEDIA_ROOT,
)
