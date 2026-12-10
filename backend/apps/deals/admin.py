from django.contrib import admin
from apps.deals.models import Deal, DealStageHistory, Pipeline, PipelineStage

admin.site.register(Pipeline)
admin.site.register(PipelineStage)
admin.site.register(Deal)
admin.site.register(DealStageHistory)
