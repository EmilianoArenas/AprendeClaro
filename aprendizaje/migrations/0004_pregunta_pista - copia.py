from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('aprendizaje', '0003_pregunta_codigo'),
    ]

    operations = [
        migrations.AddField(
            model_name='pregunta',
            name='pista',
            field=models.TextField(blank=True),
        ),
    ]
