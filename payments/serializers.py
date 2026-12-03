from rest_framework import serializers
from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source='registration.event.title', read_only=True)

    class Meta:
        model = Payment
        fields = ['id', 'registration', 'event_title', 'order_id', 'payment_id', 'amount', 'status', 'created_at']
        read_only_fields = fields          # `signature` is intentionally not exposed
