"""
URL configuration for PokeDatabase project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from pokemon import views
from django.views.generic import RedirectView


urlpatterns = [
    path('admin/', admin.site.urls),
    path("team/", views.team_builder, name="team"),
    path("", RedirectView.as_view(url="/pokemon/", permanent=False)),  # Include the URLs from the pokemon app
    path('api/', include('pokemon.api')),
    path('pokemon/', include('pokemon.urls')),  # Include the URLs from the pokemon app for pokemon_detail
]
