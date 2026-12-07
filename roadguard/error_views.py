"""Reliable error handlers independent of database-backed context processors."""
from django.http import HttpResponse
from django.template.loader import get_template


def page_not_found(request, exception):
    return HttpResponse(get_template("404.html").render({}), status=404)


def server_error(request):
    # Do not pass the request to template rendering: a database failure must not
    # trigger the notification-count context processor while rendering the 500.
    return HttpResponse(get_template("500.html").render({}), status=500)
