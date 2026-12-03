from django.db import models
from registration.models import Registration


class Payment(models.Model):
    """One row per Razorpay order (payment attempt). A booking can have several attempts."""
    STATUS_CHOICES = [
        ('created', 'Created'),
        ('success', 'Success'),
        ('failed', 'Failed'),
    ]

    registration = models.ForeignKey(Registration, on_delete=models.CASCADE, related_name='payments')
    order_id = models.CharField(max_length=100, unique=True)
    payment_id = models.CharField(max_length=100, null=True, blank=True)
    signature = models.CharField(max_length=255, null=True, blank=True)
    amount = models.PositiveIntegerField(help_text='Amount in paise (INR x 100)')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='created')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # A booking can be paid successfully only once.
            models.UniqueConstraint(
                fields=['registration'],
                condition=models.Q(status='success'),
                name='one_successful_payment_per_registration',
            )
        ]

    def __str__(self):
        return f'order_id : {self.order_id} [{self.status}]'
