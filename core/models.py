from django.db import models
from django.core.exceptions import ValidationError
import uuid

# Create your models here.
class PrimaryModel(models.Model):
    id = models.UUIDField(
         primary_key = True,
         default = uuid.uuid4,
         editable = False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    # Automatically updated every time Model.save() is called
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        abstract = True