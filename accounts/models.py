from django.conf import settings
from django.db import models
from django.core.validators import RegexValidator


class Account(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone_number = models.CharField(
        max_length=15, blank=True, null=True, unique=True,
        validators=[RegexValidator(r'^[0-9]{7,15}$', 'Enter a phone number with 7 to 15 digits.')],
    )
    pro_image = models.ImageField(upload_to='photos/accounts', blank=True)

    def __str__(self):
        return self.user.email or self.phone_number or self.user.username
