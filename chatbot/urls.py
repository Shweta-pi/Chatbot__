
from django.urls import path
from . import views

urlpatterns = [
    path('', views.chat_home, name='chat_home'),
    path('chat/', views.chatbot_response, name='chatbot_response'),
    path('history/', views.chat_history, name='chat_history'),
    path('chat/clear/', views.clear_conversation, name='clear_conversation'),
]
