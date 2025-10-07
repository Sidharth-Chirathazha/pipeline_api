from .views import *
from django.urls import path


urlpatterns = [
    path('opportunity_data/', get_opportunity_data, name='opportunity_data'),
]
