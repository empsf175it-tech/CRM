from django.contrib import admin
from apps.accounts.models import CRMPermission, LoginHistory, Role, User, UserPreference, UserSession

admin.site.register(User)
admin.site.register(Role)
admin.site.register(CRMPermission)
admin.site.register(UserPreference)
admin.site.register(UserSession)
admin.site.register(LoginHistory)
