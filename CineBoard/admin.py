from django.contrib import admin
from .models import *

admin.site.register(Movie)
admin.site.register(Genre)
admin.site.register(Tag)
admin.site.register(Rating)
admin.site.register(Comment)