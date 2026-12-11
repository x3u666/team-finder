from django.conf import settings


def features(request):
    return {"features_available": settings.TASK_VERSION == "1"}
