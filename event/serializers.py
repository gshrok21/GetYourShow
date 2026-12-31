from rest_framework import serializers
from .models import Event


class EventSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default=None)
    organizer_username = serializers.CharField(source='organizer.username', read_only=True)
    registered_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = '__all__'
        read_only_fields = ['slug', 'organizer', 'created_at', 'updated_at']

    def get_registered_count(self, obj):
        annotated = getattr(obj, 'active_registrations_count', None)
        if annotated is not None:
            return annotated
        return obj.registrations.exclude(status='cancelled').count()

    def validate(self, data):
        instance = self.instance
        is_online = data.get('is_online', instance.is_online if instance else False)
        online_link = data.get('online_link', instance.online_link if instance else None)
        is_free = data.get('is_free', instance.is_free if instance else True)
        price = data.get('price', instance.price if instance else None)
        start_date = data.get('start_date', instance.start_date if instance else None)
        end_date = data.get('end_date', instance.end_date if instance else None)

        if is_online and not online_link:
            raise serializers.ValidationError({
                "online_link": "Online link is required for online events."
            })

        if not is_free and (price is None or price <= 0):
            raise serializers.ValidationError({
                "price": "A positive price is required for paid events."
            })

        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({
                "end_date": "End date must be after start date."
            })

        return data