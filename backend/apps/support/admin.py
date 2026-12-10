from django.contrib import admin
from apps.support.models import KnowledgeBaseArticle, SupportTicket, TicketComment

admin.site.register(SupportTicket)
admin.site.register(TicketComment)
admin.site.register(KnowledgeBaseArticle)
