from django.contrib import admin
from apps.communications.models import ChatMessage, ChatRoom, CommunicationLog, EmailLog, EmailTemplate

admin.site.register(EmailTemplate)
admin.site.register(EmailLog)
admin.site.register(CommunicationLog)
admin.site.register(ChatRoom)
admin.site.register(ChatMessage)
