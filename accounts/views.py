from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from carts.models import Cart
from .forms import AccountsForm, RegisterForm, SigninForm, UserProfileForm
from .models import Account


def user_register(request):
    if request.user.is_authenticated:
        return redirect('store')
    form = RegisterForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        user_valid = form.is_valid()
        if user_valid:
            try:
                with transaction.atomic():
                    user = form.save()
                    identifier = form.cleaned_data['identifier']
                    Account.objects.create(user=user, phone_number=None if '@' in identifier else identifier)
            except IntegrityError:
                form.add_error(None, 'An account with these contact details already exists.')
            else:
                messages.success(request, 'Registration successful. You can now sign in.')
                return redirect('signin')
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'accounts/register.html', {'form': form})


def user_login(request):
    if request.user.is_authenticated:
        return redirect('store')
    next_url = request.POST.get('next', request.GET.get('next', ''))
    if not next_url or not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = reverse('profile')
    form = SigninForm(request, data=request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        previous_session = request.session.session_key
        login(request, form.get_user())
        if previous_session:
            Cart.objects.filter(cart_id=previous_session).update(cart_id=request.session.session_key)
        messages.success(request, 'You are now signed in.')
        return redirect(next_url)
    return render(request, 'accounts/signin.html', {'form': form, 'next': next_url})


@login_required(login_url='signin')
def profile(request):
    account, _ = Account.objects.get_or_create(user=request.user)
    form = UserProfileForm(request.POST if request.method == 'POST' else None, instance=request.user)
    account_form = AccountsForm(request.POST if request.method == 'POST' else None,
                                request.FILES or None, instance=account)
    if request.method == 'POST':
        user_valid = form.is_valid()
        account_valid = account_form.is_valid()
        if user_valid and account_valid:
            if not form.cleaned_data.get('email') and not account_form.cleaned_data.get('phone_number'):
                form.add_error('email', 'Keep at least one email address or phone number so you can sign in.')
            else:
                try:
                    with transaction.atomic():
                        form.save()
                        account_form.save()
                except IntegrityError:
                    account_form.add_error(None, 'These contact details are already in use.')
                else:
                    messages.success(request, 'Your profile has been updated.')
                    return redirect('profile')
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'accounts/profile.html', {'form': form, 'account_form': account_form})


@require_POST
def user_logout(request):
    logout(request)
    messages.success(request, 'You have been signed out.')
    return redirect('store')
