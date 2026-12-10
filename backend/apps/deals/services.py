from apps.deals.models import Pipeline, PipelineStage

DEFAULT_STAGES = [
    ("New Opportunity", 1, 10, "#6366f1", False, False),
    ("Qualified", 2, 25, "#3b82f6", False, False),
    ("Meeting Scheduled", 3, 45, "#06b6d4", False, False),
    ("Proposal Sent", 4, 65, "#f59e0b", False, False),
    ("Negotiation", 5, 85, "#a855f7", False, False),
    ("Won", 6, 100, "#10b981", True, False),
    ("Lost", 7, 0, "#ef4444", False, True),
]


def create_default_pipeline_for_company(company):
    pipeline, created = Pipeline.objects.get_or_create(
        company=company,
        is_default=True,
        defaults={
            "name": "Enterprise Sales Pipeline",
            "description": "Standard B2B sales pipeline from initial opportunity to closing.",
            "is_active": True,
        },
    )
    if created or pipeline.stages.count() == 0:
        for name, order, prob, color, is_won, is_lost in DEFAULT_STAGES:
            PipelineStage.objects.get_or_create(
                company=company,
                pipeline=pipeline,
                name=name,
                defaults={
                    "order": order,
                    "probability": prob,
                    "color": color,
                    "is_won": is_won,
                    "is_lost": is_lost,
                },
            )
    return pipeline
