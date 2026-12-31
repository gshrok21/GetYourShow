from rest_framework import serializers
from .models import CustomUser_details


class user_serializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser_details
        fields = [
            'id',
            'email',
            'username',
            'first_name',
            'last_name',
            'mob',
            'is_seller',
            'is_active',
            'is_staff',
            'last_login',
            'password',
        ]
        read_only_fields = ['id', 'is_active', 'is_staff', 'last_login']
        extra_kwargs = {
            'password': {'write_only': True},
        }

    def create(self, validated_data):
        return CustomUser_details.objects.create_user(**validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)

        instance.save()
        return instance