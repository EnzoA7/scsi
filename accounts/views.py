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
        form = super().get_form(form_class)
        for field in form.fields.values():
            classes = field.widget.attrs.get('class', '').split()
            if 'form-control' not in classes:
                classes.append('form-control')
            field.widget.attrs['class'] = ' '.join(classes)
        return form


@method_decorator(login_not_required, name='dispatch')
class SignupView(FormView):
    form_class = SignupForm
    template_name = 'accounts/signup.html'
    success_url = reverse_lazy('accounts:login')

    def form_valid(self, form):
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
    template_name = 'accounts/login.html'
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True


class PasswordResetView(DuraluxFormMixin, auth_views.PasswordResetView):
    template_name = 'accounts/password_reset_form.html'
    email_template_name = 'accounts/password_reset_email.txt'
    subject_template_name = 'accounts/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = 'accounts/password_reset_done.html'


class PasswordResetConfirmView(
    DuraluxFormMixin, auth_views.PasswordResetConfirmView
):
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = 'accounts/password_reset_complete.html'
