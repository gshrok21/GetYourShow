from rest_framework import serializers
from event.models import Event
from user_records.models import CustomUser_details
from .models import Registration
from django.conf import settings

class EventSummarySerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    class Meta:

        model = Event
        fields = ['id', 'title', 'slug', 'start_date', 'end_date', 'location',
                  'is_online', 'image','image_url', 'is_free', 'price', 'status']

    def get_image_url(self, obj):
        if obj.image:
            return (
                f"{settings.SUPABASE_URL}"
                f"/storage/v1/object/public/"
                f"{settings.SUPABASE_S3_BUCKET}/"
                f"{obj.image.name}"
            )
        return None


class AttendeeSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser_details
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'mob']


class RegistrationSerializer(serializers.ModelSerializer):
    event_detail = EventSummarySerializer(source='event', read_only=True)
    invoice_id = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Registration
        fields = '__all__'
        # The client only chooses the event. Everything else is set by the server.
        read_only_fields = ['user', 'status', 'order_id', 'amount_to_pay', 'paid', 'checked_in',
                            'checked_in_at', 'registered_at', 'cancelled_at']
        validators = []      # duplicate-booking rule is enforced in the view (it ignores cancelled bookings)

    def get_invoice_id(self, obj):
        inv = getattr(obj, 'invoice', None)       # None until the invoice has been generated
        return inv.id if inv and inv.file else None

    def get_payment(self, obj):
        payments = list(obj.payments.all())        # served from prefetch in the views
        if not payments:
            return None
        p = max(payments, key=lambda x: x.created_at)
        return {'status': p.status, 'order_id': p.order_id, 'payment_id': p.payment_id, 'created_at': p.created_at}


class OrganizerRegistrationSerializer(RegistrationSerializer):
    user_detail = AttendeeSummarySerializer(source='user', read_only=True)
