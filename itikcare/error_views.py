"""Friendly error pages (400 / 403 / 404 / 429 / 500, plus CSRF failures).

Django's defaults are bare "403 Forbidden"-style pages. These render
templates/errors/<code>.html instead, in plain language for farmers.
Wired up in itikcare/urls.py (handler400/403/404/500) and settings.CSRF_FAILURE_VIEW.
"""
from django.shortcuts import render
from django_ratelimit.exceptions import Ratelimited


def _page(request, template, status):
    return render(request, template, status=status)


def bad_request(request, exception=None):
    return _page(request, "errors/400.html", 400)


def permission_denied(request, exception=None):
    # django-ratelimit raises Ratelimited (a PermissionDenied subclass): it means
    # "slow down", not "you aren't allowed", so give it its own wording. The status
    # stays 403 (existing behaviour the tests rely on).
    if isinstance(exception, Ratelimited):
        return _page(request, "errors/429.html", 403)
    return _page(request, "errors/403.html", 403)


def page_not_found(request, exception=None):
    return _page(request, "errors/404.html", 404)


def server_error(request):
    return _page(request, "errors/500.html", 500)


def csrf_failure(request, reason=""):
    return _page(request, "errors/403_csrf.html", 403)
