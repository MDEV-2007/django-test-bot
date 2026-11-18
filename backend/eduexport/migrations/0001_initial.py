from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='ExportTombstone',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('profile_id', models.BigIntegerField(unique=True)),
                ('deleted_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('reason', models.CharField(choices=[('self_service', "O'quvchi o'zi o'chirdi"), ('profile_deleted', "Profil admin tomonidan o'chirildi")], max_length=20)),
            ],
            options={
                'verbose_name': 'Eksport tombstone',
                'verbose_name_plural': 'Eksport tombstonelari',
                'ordering': ['id'],
            },
        ),
    ]
