from django.conf import settings


def static_files(request):
    """Tell templates whether static URLs are content-hashed (they add a cache-buster only when they aren't).

    With DEBUG on, {% static %} returns plain names even if a collectstatic manifest
    exists, so without the cache-buster a browser can keep showing an old stylesheet.
    """
    return {"use_hashed_static": settings.USE_HASHED_STATIC and not settings.DEBUG}
