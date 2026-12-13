from django.test import SimpleTestCase
from django.urls import get_resolver
from django.urls.resolvers import URLResolver


def route_patterns(resolver):
    for entry in resolver.url_patterns:
        if isinstance(entry, URLResolver):
            yield from route_patterns(entry)
        else:
            yield entry


class NoPutRouteTests(SimpleTestCase):
    def test_no_route_accepts_put(self):
        offenders = [
            str(pattern.pattern)
            for pattern in route_patterns(get_resolver())
            if "put" in getattr(pattern.callback, "actions", {})
        ]

        self.assertEqual(offenders, [])
