from django.db import migrations, models

from eduexport.triggers import install_postgres, install_postgres_v1


class Migration(migrations.Migration):
    """Contract v1.4.0: record the writing transaction id on every change row.

    Additive only: a new column with a database default (existing rows get 0, which sorts
    them before every real transaction id) and an index; the trigger functions are
    replaced in place (CREATE OR REPLACE), reversing restores the 0002 functions.
    """

    dependencies = [
        ('eduexport', '0002_change_log'),
    ]

    operations = [
        migrations.AddField(
            model_name='exportchange',
            name='txid',
            field=models.BigIntegerField(db_default=0),
        ),
        migrations.AddIndex(
            model_name='exportchange',
            index=models.Index(fields=['txid', 'id'], name='eduexport_change_txid_idx'),
        ),
        migrations.RunPython(install_postgres, install_postgres_v1),
    ]
