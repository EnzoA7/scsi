from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.models import TimeStampedModel

from .managers import UserManager
from .validators import normalize_cnpj, validate_cnpj

SUPERUSER_BROKERAGE_ERROR = _(
    'Superusuários da plataforma não pertencem a uma corretora.'
)


class Brokerage(TimeStampedModel):
    name = models.CharField('razão social', max_length=200)
    cnpj = models.CharField(
        'CNPJ',
        max_length=14,
        unique=True,
        validators=[validate_cnpj],
    )
    trade_name = models.CharField('nome fantasia', max_length=200, blank=True)
    email = models.EmailField('email', blank=True)
    phone = models.CharField('telefone', max_length=30, blank=True)
    address = models.TextField('endereço', blank=True)
    is_active = models.BooleanField('ativa', default=True)

    class Meta:
        ordering = ('name',)
        verbose_name = 'corretora'
        verbose_name_plural = 'corretoras'

    def clean(self):
        super().clean()
        self.cnpj = normalize_cnpj(self.cnpj)
        validate_cnpj(self.cnpj)

    def save(self, *args, **kwargs):
        self.cnpj = normalize_cnpj(self.cnpj)
        validate_cnpj(self.cnpj)
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.trade_name or self.name


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    class Role(models.TextChoices):
        OWNER = 'owner', _('Dono / administrador')
        AGENT = 'agent', _('Agente')
        PRODUCER = 'producer', _('Produtor')

    class ThemePreference(models.TextChoices):
        LIGHT = 'light', _('Claro')
        DARK = 'dark', _('Escuro')

    email = models.EmailField('email', unique=True)
    full_name = models.CharField('nome completo', max_length=150)
    brokerage = models.ForeignKey(
        Brokerage,
        on_delete=models.PROTECT,
        related_name='users',
        verbose_name='corretora',
        null=True,
        blank=True,
    )
    role = models.CharField(
        'papel', max_length=10, choices=Role.choices, default=Role.OWNER
    )
    theme_preference = models.CharField(
        'tema da interface',
        max_length=5,
        choices=ThemePreference.choices,
        default=ThemePreference.LIGHT,
    )
    is_active = models.BooleanField('ativo', default=True)
    is_staff = models.BooleanField('acesso ao admin', default=False)
    date_joined = models.DateTimeField('cadastrado em', default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        ordering = ('full_name', 'email')
        verbose_name = 'usuário'
        verbose_name_plural = 'usuários'
        permissions = [
            ('manage_brokerage_users', 'Pode gerenciar usuários da corretora'),
            (
                'view_brokerage_records',
                'Pode consultar todos os dados da corretora',
            ),
            ('view_team_records', 'Pode consultar dados da equipe atribuída'),
            (
                'view_assigned_records',
                'Pode consultar os próprios dados atribuídos',
            ),
        ]

    def clean(self):
        super().clean()
        self.email = UserManager.normalize_email(self.email)
        if self.role not in self.Role.values:
            raise ValidationError({'role': _('Selecione um papel válido.')})
        if not self.is_superuser and self.brokerage_id is None:
            raise ValidationError(
                {'brokerage': _('Associe o usuário a uma corretora.')}
            )
        if self.is_superuser and self.brokerage_id is not None:
            raise ValidationError(
                {'brokerage': SUPERUSER_BROKERAGE_ERROR}
            )

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email(self.email)
        if self.role not in self.Role.values:
            raise ValidationError({'role': _('Selecione um papel válido.')})
        if not self.is_superuser and self.brokerage_id is None:
            raise ValidationError(
                {'brokerage': _('Associe o usuário a uma corretora.')}
            )
        if self.is_superuser and self.brokerage_id is not None:
            raise ValidationError(
                {'brokerage': SUPERUSER_BROKERAGE_ERROR}
            )

        super().save(*args, **kwargs)
        self._sync_role_group()

    def _sync_role_group(self):
        from django.contrib.auth.models import Group

        role_groups = Group.objects.filter(name__in=User.Role.values)
        if self.is_superuser:
            self.groups.remove(*role_groups)
            return

        current_group, _ = Group.objects.get_or_create(name=self.role)
        self.groups.remove(*role_groups.exclude(pk=current_group.pk))
        self.groups.add(current_group)

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name.split()[0] if self.full_name else self.email

    def email_user(self, subject, message, from_email=None, **kwargs):
        from django.core.mail import send_mail

        send_mail(subject, message, from_email, [self.email], **kwargs)

    def __str__(self):
        return self.full_name
