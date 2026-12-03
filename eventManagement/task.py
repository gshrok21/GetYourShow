# eventManagement/task.py
from celery import shared_task
from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from weasyprint import HTML

from invoice.models import Invoice
from registration.models import Registration


@shared_task
def generate_invoice_task(registration_id):
    """Create (once) the PDF invoice for a paid booking and return the Invoice id."""
    reg = Registration.objects.select_related('event', 'user').get(id=registration_id)
    invoice, _ = Invoice.objects.get_or_create(registration=reg, defaults={'user': reg.user})
    if invoice.file:                      # already generated: running the task again is harmless
        return invoice.id

    payment = reg.payments.filter(status='success').order_by('-created_at').first()
    html = render_to_string('invoice.html', {
        'invoice': invoice,
        'reg': reg,
        'event': reg.event,
        'customer': reg.user,
        'payment': payment,
    })
    pdf = HTML(string=html).write_pdf()
    invoice.file.save(f"invoice_{invoice.number or invoice.id}.pdf", ContentFile(pdf))
    return invoice.id
