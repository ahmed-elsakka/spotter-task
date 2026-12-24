from django.urls import path

from planner import views

urlpatterns = [
    path("api/health", views.HealthView.as_view()),
    path("api/places", views.PlaceSearchView.as_view()),
    path("api/places/at", views.PlaceAtView.as_view()),
    path("api/plans", views.PlanView.as_view()),
    path("api/corridor", views.CorridorView.as_view()),
]
