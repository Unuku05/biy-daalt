from uuid import uuid4

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from .contacts import normalize_phone
from .models import Account

User = get_user_model()


def unique_email(value, user_pk=None):
    email = forms.EmailField(max_length=150).clean(value).lower()
    users = User.objects.exclude(pk=user_pk)
    if users.filter(email__iexact=email).exists() or users.filter(username__iexact=email).exists():
        raise forms.ValidationError('An account with this email already exists.')
    return email


def unique_phone(value, user_pk=None):
    phone = normalize_phone(value)
    if (Account.objects.exclude(user_id=user_pk).filter(phone_number=phone).exists()
            or User.objects.exclude(pk=user_pk).filter(username=phone).exists()):
        raise forms.ValidationError('An account with this phone number already exists.')
    return phone


class RegisterForm(forms.ModelForm):
    identifier = forms.CharField(label='Email or phone number', max_length=150, widget=forms.TextInput(attrs={
        'placeholder': 'Enter email or phone number', 'autocomplete': 'username',
    }))
    password = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={
        'placeholder': 'Enter password', 'autocomplete': 'new-password',
    }))
    repeat_password = forms.CharField(label='Confirm password', strip=False, widget=forms.PasswordInput(attrs={
        'placeholder': 'Confirm password', 'autocomplete': 'new-password',
    }))

    class Meta:
        model = User
        fields = ('identifier', 'password', 'repeat_password')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_identifier(self):
        value = self.cleaned_data['identifier']
        return unique_email(value) if '@' in value else unique_phone(value)

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        if password and cleaned.get('repeat_password') and password != cleaned['repeat_password']:
            self.add_error('repeat_password', 'Passwords do not match.')
        if password:
            identifier = cleaned.get('identifier', '')
            user = User(email=identifier if '@' in identifier else '')
            try:
                validate_password(password, user)
            except forms.ValidationError as error:
                self.add_error('password', error)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        identifier = self.cleaned_data['identifier']
        user.username = uuid4().hex
        user.email = identifier if '@' in identifier else ''
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class UserProfileForm(forms.ModelForm):
    email = forms.EmailField(max_length=150, required=False)

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_email(self):
        value = self.cleaned_data.get('email')
        return unique_email(value, self.instance.pk) if value else ''


class AccountsForm(forms.ModelForm):
    phone_number = forms.CharField(required=False, max_length=40, widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Phone number', 'type': 'tel', 'autocomplete': 'tel',
    }))

    class Meta:
        model = Account
        fields = ('phone_number', 'pro_image')
        labels = {'pro_image': 'Profile photo (optional)'}
        widgets = {
            'pro_image': forms.ClearableFileInput(attrs={'class': 'form-control-file', 'accept': 'image/*'}),
        }

    def clean_phone_number(self):
        value = self.cleaned_data.get('phone_number')
        return unique_phone(value, self.instance.user_id) if value else None


class SigninForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'Enter a correct email or phone number and password.',
    }
    username = forms.CharField(label='Email or phone number', widget=forms.TextInput(attrs={
        'class': 'form-control', 'placeholder': 'Email or phone number', 'autocomplete': 'username',
    }))
    password = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={
        'class': 'form-control', 'placeholder': 'Password', 'autocomplete': 'current-password',
    }))

    def clean(self):
        identifier = self.cleaned_data.get('username', '').strip()
        user = None
        if '@' in identifier:
            user = User.objects.filter(email__iexact=identifier).first()
            # A changed email must no longer work through a legacy username.
            self.cleaned_data['username'] = user.username if user else uuid4().hex
        else:
            try:
                phone = normalize_phone(identifier)
            except forms.ValidationError:
                pass
            else:
                account = Account.objects.select_related('user').filter(phone_number=phone).first()
                user = account.user if account else None
            if user:
                self.cleaned_data['username'] = user.username
        return super().clean()
