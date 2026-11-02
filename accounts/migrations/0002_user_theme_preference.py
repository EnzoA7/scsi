from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='theme_preference',
            field=models.CharField(
                choices=[('light', 'Claro'), ('dark', 'Escuro')],
                default='light',
                max_length=5,
                verbose_name='tema da interface',
            ),
        ),
    ]
