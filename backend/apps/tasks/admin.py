from django.contrib import admin
from apps.tasks.models import Activity, Task, TaskAttachment, TaskComment

admin.site.register(Task)
admin.site.register(TaskComment)
admin.site.register(TaskAttachment)
admin.site.register(Activity)
