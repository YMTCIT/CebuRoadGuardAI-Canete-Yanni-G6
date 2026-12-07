"""Unread alert badge for logged-in personnel."""
from .models import AlertNotification


def unread_alert_count(request):
    user = request.user
    if not user.is_authenticated or not (user.is_roadguard_admin or user.is_traffic_officer):
        return {"roadguard_unread_alerts": 0}
    return {"roadguard_unread_alerts": AlertNotification.objects.filter(
        recipient=user, read_at__isnull=True
    ).count()}
