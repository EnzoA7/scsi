"""Database manager for normalized email-based user accounts."""

from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """Manager for email-authenticated users."""

    use_in_migrations = True

    @staticmethod
    def normalize_email(email):
        """Normalize an email for case-insensitive account identity."""
        return BaseUserManager.normalize_email(email).strip().lower()

    def _create_user(self, email, full_name, password, **extra_fields):
        """Build, hash credentials for, and persist a user instance."""
        if not email:
            raise ValueError('O email é obrigatório.')
        if not full_name:
            raise ValueError('O nome completo é obrigatório.')

        user = self.model(
            email=self.normalize_email(email),
            full_name=full_name.strip(),
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, full_name, password=None, **extra_fields):
        """Create a regular user with non-privileged defaults."""
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, full_name, password, **extra_fields)

    def create_superuser(
        self, email, full_name, password=None, **extra_fields
    ):
        """Create a platform superuser and reject tenant membership."""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('brokerage', None)
        extra_fields.setdefault('role', 'owner')

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superusuários devem ter is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superusuários devem ter is_superuser=True.')
        if extra_fields.get('brokerage') is not None:
            raise ValueError(
                'Superusuários da plataforma não podem ter corretora.'
            )

        return self._create_user(email, full_name, password, **extra_fields)
