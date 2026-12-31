import razorpay
from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import (
    CreateAPIView,
    GenericAPIView,
    ListAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.mixins import CreateModelMixin, ListModelMixin
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from category.models import event_category
from category.serializers import category_serializer
from event.isowner import IsOwner
from event.models import Event
from event.serializers import EventSerializer
from invoice.models import Invoice
from payments.models import Payment
from payments.serializers import PaymentSerializer
from registration.models import Registration
from registration.serializers import (
    OrganizerRegistrationSerializer,
    RegistrationSerializer,
)
from user_records.models import CustomUser_details
from user_records.serializers import user_serializer

from .task import generate_invoice_task


def _annotated_events():
    return Event.objects.select_related('category', 'organizer').annotate(
        active_registrations_count=Count(
            'registrations',
            filter=~Q(registrations__status='cancelled'),
        )
    )


def _check_event_owner(user, event):
    if event.organizer != user and not user.is_staff:
        raise PermissionDenied('You do not have permission to manage this event.')


# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------
class user_api(APIView):
    authentication_classes = [JWTAuthentication]

    def get_permissions(self):
        if self.request.method == 'POST':
            return [AllowAny()]
        return [IsAuthenticated()]

    def _check_user_access(self, request, pk):
        if pk is None:
            raise ValidationError({'detail': 'User id is required.'})
        if request.user.pk != pk and not request.user.is_staff:
            raise PermissionDenied('You can only access your own account.')

    def get(self, request, pk=None, format=None):
        if pk is not None:
            self._check_user_access(request, pk)
            obj = get_object_or_404(CustomUser_details, pk=pk)
            return Response(user_serializer(obj).data)

        if request.user.is_staff:
            obj = CustomUser_details.objects.all().order_by('id')
            return Response(user_serializer(obj, many=True).data)
        return Response([user_serializer(request.user).data])

    def post(self, request):
        serializer = user_serializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response(
                {'msg': 'data saved', 'user': user_serializer(user).data},
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk=None, format=None):
        self._check_user_access(request, pk)
        obj = get_object_or_404(CustomUser_details, pk=pk)
        serializer = user_serializer(obj, data=request.data, partial=True)
        if serializer.is_valid():
            user = serializer.save()
            return Response({'msg': 'updated record', 'user': user_serializer(user).data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk=None, format=None):
        self._check_user_access(request, pk)
        obj = get_object_or_404(CustomUser_details, pk=pk)
        obj.delete()
        return Response({'msg': 'deleted record'})


class current_user_api(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(user_serializer(request.user).data)

    def patch(self, request):
        serializer = user_serializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            user = serializer.save()
            return Response({'msg': 'updated record', 'user': user_serializer(user).data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        request.user.delete()
        return Response({'msg': 'deleted record'})


# --------------------------------------------------------------------------
# Categories and events
# --------------------------------------------------------------------------
class listcategories(GenericAPIView, ListModelMixin, CreateModelMixin):
    authentication_classes = [JWTAuthentication]
    queryset = event_category.objects.all().order_by('name')
    serializer_class = category_serializer

    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get(self, request):
        return self.list(request)

    def post(self, request):
        return self.create(request)


class listevent(ListAPIView, CreateAPIView):
    authentication_classes = [JWTAuthentication]
    serializer_class = EventSerializer

    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = _annotated_events()
        params = self.request.query_params

        requested_status = params.get('status')
        if requested_status and self.request.user.is_authenticated and self.request.user.is_staff:
            qs = qs.filter(status=requested_status)
        else:
            qs = qs.filter(status='published')

        category = params.get('category')
        if category:
            if category.isdigit():
                qs = qs.filter(category_id=int(category))
            else:
                qs = qs.filter(category__slug=category)

        search = params.get('search')
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(location__icontains=search)
            )

        is_free = params.get('is_free')
        if is_free in ('true', 'false'):
            qs = qs.filter(is_free=(is_free == 'true'))

        is_online = params.get('is_online')
        if is_online in ('true', 'false'):
            qs = qs.filter(is_online=(is_online == 'true'))

        return qs.order_by('start_date', '-created_at')

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)


class myevent(ListAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = EventSerializer

    def get_queryset(self):
        qs = _annotated_events().filter(organizer=self.request.user)
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs.order_by('-created_at')


class modifyevent(RetrieveUpdateDestroyAPIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsOwner]
    serializer_class = EventSerializer
    lookup_field = 'slug'

    def get_queryset(self):
        return _annotated_events()


class EventPublishView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, slug):
        event = get_object_or_404(_annotated_events(), slug=slug)
        _check_event_owner(request.user, event)

        if event.status == 'completed':
            raise ValidationError({'status': ['A completed event cannot be published.']})
        if event.status == 'cancelled':
            raise ValidationError({'status': ['A cancelled event cannot be published.']})
        if event.is_online and not event.online_link:
            raise ValidationError({'online_link': ['Online link is required before publishing.']})
        if not event.is_free and (event.price is None or event.price <= 0):
            raise ValidationError({'price': ['A positive price is required before publishing.']})

        event.status = 'published'
        event.save(update_fields=['status', 'updated_at'])
        return Response(EventSerializer(event, context={'request': request}).data)


class EventCancelView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, slug):
        event = get_object_or_404(_annotated_events(), slug=slug)
        _check_event_owner(request.user, event)

        if event.status == 'cancelled':
            raise ValidationError({'status': ['This event is already cancelled.']})
        if event.status == 'completed':
            raise ValidationError({'status': ['A completed event cannot be cancelled.']})

        event.status = 'cancelled'
        event.save(update_fields=['status', 'updated_at'])
        return Response(EventSerializer(event, context={'request': request}).data)


class EventRegistrationsView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        event = get_object_or_404(Event, slug=slug)
        _check_event_owner(request.user, event)

        regs = (
            Registration.objects.filter(event=event)
            .select_related('event', 'user', 'invoice')
            .prefetch_related('payments')
            .order_by('-registered_at')
        )
        return Response(
            OrganizerRegistrationSerializer(regs, many=True, context={'request': request}).data
        )


# --------------------------------------------------------------------------
# Bookings (registrations)
# --------------------------------------------------------------------------
class Register(viewsets.ViewSet):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def _own(self, request):
        return (
            Registration.objects.filter(user=request.user)
            .select_related('event', 'invoice')
            .prefetch_related('payments')
        )

    def _data(self, request, obj, many=False):
        return RegistrationSerializer(obj, many=many, context={'request': request}).data

    def list(self, request):
        """The logged-in customer's bookings, newest first (plain array)."""
        return Response(self._data(request, self._own(request), many=True))

    def retrieve(self, request, pk=None):
        return Response(self._data(request, get_object_or_404(self._own(request), pk=pk)))

    def create(self, request):
        """Client sends only `event`. User and amount are decided here."""
        serializer = RegistrationSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=serializer.validated_data['event'].pk)

            if event.status != 'published':
                raise ValidationError({'event': ['This event is not open for registration.']})
            if event.end_date < timezone.now():
                raise ValidationError({'event': ['This event has already ended.']})

            active = Registration.objects.filter(event=event).exclude(status='cancelled')
            if active.filter(user=request.user).exists():
                raise ValidationError({'non_field_errors': ['You are already registered for this event.']})
            if event.capacity and active.count() >= event.capacity:
                raise ValidationError({'event': ['This event is sold out.']})

            if event.is_free:
                amount = 0
            elif event.price:
                amount = event.price
            else:
                raise ValidationError({'event': ['This event has no ticket price set.']})

            instance = serializer.save(user=request.user, amount_to_pay=amount)

        instance = self._own(request).get(pk=instance.pk)
        return Response(
            {'msg': 'details saved', 'context': self._data(request, instance)},
            status=status.HTTP_201_CREATED,
        )

    def destroy(self, request, pk=None):
        reg = get_object_or_404(self._own(request), pk=pk)
        if reg.paid:
            raise ValidationError({'detail': 'A paid booking cannot be deleted. Cancel it instead.'})
        reg.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Customer cancels their own booking. No automatic refund is made."""
        with transaction.atomic():
            reg = get_object_or_404(
                Registration.objects.select_for_update(),
                pk=pk,
                user=request.user,
            )
            if reg.status in ('cancelled', 'attended'):
                raise ValidationError({'detail': f'A {reg.status} booking cannot be cancelled.'})
            reg.cancel()
        return Response({
            'detail': 'Booking cancelled.',
            'registration': self._data(request, self._own(request).get(pk=reg.pk)),
        })

    @action(detail=True, methods=['post'])
    def check_in(self, request, pk=None):
        """Organiser of the event checks a customer in."""
        qs = Registration.objects.filter(pk=pk)
        if not request.user.is_staff:
            qs = qs.filter(event__organizer=request.user)
        reg = get_object_or_404(qs)
        if reg.checked_in:
            raise ValidationError({'detail': 'Already checked in.'})
        if reg.status == 'cancelled':
            raise ValidationError({'detail': 'This booking is cancelled.'})
        if reg.amount_to_pay > 0 and not reg.paid:
            raise ValidationError({'detail': 'This booking has not been paid.'})
        reg.check_in()
        return Response({'detail': 'Checked in'})


# --------------------------------------------------------------------------
# Invoices
# --------------------------------------------------------------------------
class DownloadInvoice(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, invoice_id):
        invoice = get_object_or_404(Invoice, id=invoice_id, user=request.user)
        if not invoice.file:
            raise Http404('Invoice file is not ready yet.')
        return FileResponse(
            invoice.file.open('rb'),
            as_attachment=True,
            filename=f'invoice_{invoice.number or invoice.id}.pdf',
        )


# --------------------------------------------------------------------------
# Payments (Razorpay)
# --------------------------------------------------------------------------
def _razorpay():
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


class CreateOrderView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_id = request.data.get('_id')
        if raw_id is None:
            raw_id = request.data.get('registration_id')
        try:
            pk = int(raw_id)
        except (TypeError, ValueError):
            return Response(
                {'detail': '_id (the booking id) is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reg = get_object_or_404(
            Registration.objects.select_related('event'),
            id=pk,
            user=request.user,
        )
        if reg.status == 'cancelled':
            return Response({'detail': 'This booking has been cancelled.'}, status=status.HTTP_400_BAD_REQUEST)
        if reg.event.status == 'cancelled':
            return Response({'detail': 'This event has been cancelled.'}, status=status.HTTP_400_BAD_REQUEST)
        if reg.paid:
            return Response({'detail': 'This booking is already paid.'}, status=status.HTTP_400_BAD_REQUEST)
        if reg.amount_to_pay <= 0:
            return Response({'detail': 'No payment is required for this booking.'}, status=status.HTTP_400_BAD_REQUEST)

        amount_paise = int((reg.amount_to_pay * 100).to_integral_value())
        try:
            order = _razorpay().order.create(data={
                'amount': amount_paise,
                'currency': 'INR',
                'payment_capture': 1,
                'receipt': f'reg_{reg.id}',
            })
        except Exception:
            return Response(
                {'detail': 'Could not create the payment order. Please try again.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        with transaction.atomic():
            Payment.objects.create(
                registration=reg,
                order_id=order['id'],
                amount=amount_paise,
                status='created',
            )
            reg.order_id = order['id']
            reg.save(update_fields=['order_id'])

        return Response({
            'order_id': order['id'],
            'amount': order['amount'],
            'key': settings.RAZORPAY_KEY_ID,
        })


class VerifyPaymentView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        order_id = data.get('razorpay_order_id')
        payment_id = data.get('razorpay_payment_id')
        signature = data.get('razorpay_signature')

        def fail(message, code=status.HTTP_400_BAD_REQUEST):
            return Response({'status': 'Payment failed', 'error': message}, status=code)

        if not (order_id and payment_id and signature):
            return fail('razorpay_order_id, razorpay_payment_id and razorpay_signature are required.')

        try:
            _razorpay().utility.verify_payment_signature({
                'razorpay_order_id': order_id,
                'razorpay_payment_id': payment_id,
                'razorpay_signature': signature,
            })
        except Exception as e:
            Payment.objects.filter(
                order_id=order_id,
                registration__user=request.user,
                status='created',
            ).update(status='failed')
            return fail(str(e) or 'Payment signature could not be verified.')

        with transaction.atomic():
            payment = (
                Payment.objects.select_for_update()
                .select_related('registration')
                .filter(order_id=order_id, registration__user=request.user)
                .first()
            )
            if payment is None:
                reg = Registration.objects.filter(order_id=order_id, user=request.user).first()
                if reg is None:
                    return fail('No booking found for this order on your account.')
                payment = Payment(
                    registration=reg,
                    order_id=order_id,
                    amount=int((reg.amount_to_pay * 100).to_integral_value()),
                )
            reg = payment.registration
            if payment.status != 'success':
                payment.payment_id = payment_id
                payment.signature = signature
                payment.status = 'success'
                payment.save()
                reg.paid = True
                reg.save(update_fields=['paid'])

        task_id = None
        if not Invoice.objects.filter(registration=reg).exclude(file='').exists():
            try:
                task_id = generate_invoice_task.delay(reg.id).id
            except Exception:
                task_id = None

        reg = (
            Registration.objects.select_related('event', 'invoice')
            .prefetch_related('payments')
            .get(pk=reg.pk)
        )
        return Response({
            'status': 'Payment successful',
            'invoice_task': task_id,
            'registration_details': RegistrationSerializer(reg, context={'request': request}).data,
        })


class PaymentListView(ListAPIView):
    """The logged-in customer's payment attempts and results, newest first (paginated)."""
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        return (
            Payment.objects.filter(registration__user=self.request.user)
            .select_related('registration__event')
            .order_by('-created_at')
        )
