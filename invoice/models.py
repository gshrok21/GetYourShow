from django.db import models
from user_records.models import CustomUser_details as user


class Invoice(models.Model):
    user = models.ForeignKey(user, on_delete=models.CASCADE)
    # Link to the booking this invoice was issued for. Older invoices keep registration=None.
    registration = models.OneToOneField(
        'registration.Registration',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='invoice',
    )
    number = models.CharField(max_length=30, unique=True, null=True, blank=True)   # e.g. GYS-2026-000007
    file = models.FileField(upload_to='invoices/')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.number:
            self.number = f"GYS-{self.created_at.year}-{self.pk:06d}"
            super().save(update_fields=['number'])

    def __str__(self):
        return f"Invoice {self.number or self.id}"
