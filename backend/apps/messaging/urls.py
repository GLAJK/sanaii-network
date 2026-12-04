from django.urls import path

from .views import (
    ConversationListCreateView,
    ConversationMessagesView,
    ConversationReadView,
)

urlpatterns = [
    path("conversations", ConversationListCreateView.as_view(), name="conversation-list-create"),
    path("conversations/<uuid:id>/messages", ConversationMessagesView.as_view(), name="conversation-messages"),
    path("conversations/<uuid:id>/read", ConversationReadView.as_view(), name="conversation-read"),
]
