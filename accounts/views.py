"""Authentication and signup views for brokerage users."""

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.db import IntegrityError
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import FormView

from .forms import EmailAuthenticationForm, SignupForm


class DuraluxFormMixin:
    """Apply the Duralux/Bootstrap form-control class to native auth forms."""

    def get_form(self, form_class=None):
        """Add the shared form class without duplicating existing classes."""
        form = super().get_form(form_class)
        for field in form.fields.values():
            classes = field.widget.attrs.get('class', '').split()
            if 'form-control' not in classes:
                classes.append('form-control')
            field.widget.attrs['class'] = ' '.join(classes)
        return form


@method_decorator(login_not_required, name='dispatch')
class SignupView(FormView):
    """Register a brokerage owner and report duplicate identity conflicts."""

    form_class = SignupForm
    template_name = 'accounts/signup.html'
    success_url = reverse_lazy('accounts:login')

    def form_valid(self, form):
        """Save signup data and handle concurrent uniqueness conflicts."""
        try:
            form.save()
        except IntegrityError:
            form.add_error(
                None,
                'Não foi possível concluir o cadastro: '
                'o email ou CNPJ já está em uso.',
            )
            return self.form_invalid(form)

        messages.success(
            self.request,
            'Corretora cadastrada. Entre com seu email e senha '
            'para continuar.',
        )
        return super().form_valid(form)


class LoginView(auth_views.LoginView):
    """Authenticate by email and redirect users who are already logged in."""

    template_name = 'accounts/login.html'
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True


class PasswordResetView(DuraluxFormMixin, auth_views.PasswordResetView):
    """Start password recovery with the project's styled form."""

    template_name = 'accounts/password_reset_form.html'
    email_template_name = 'accounts/password_reset_email.txt'
    subject_template_name = 'accounts/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    """Confirm that a password reset email was requested."""

    template_name = 'accounts/password_reset_done.html'


class PasswordResetConfirmView(
    DuraluxFormMixin, auth_views.PasswordResetConfirmView
):
    """Validate a password-reset token and accept the replacement password."""

    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    """Confirm that the user's password was reset successfully."""

    template_name = 'accounts/password_reset_complete.html'
