from django.utils import translation


class ApiLanguageMiddleware:
    """Answer the mobile app in the language it asks for.

    The website is only written in English, so its pages are left alone.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith("/api/"):
            return self.get_response(request)
        with translation.override(translation.get_language_from_request(request)):
            return self.get_response(request)
