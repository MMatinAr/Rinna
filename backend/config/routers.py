from rest_framework.routers import SimpleRouter


class NoPutRouter(SimpleRouter):
    """Full replacement through PUT is closed across the API; PATCH is the only edit."""

    def get_method_map(self, viewset, method_map):
        return super().get_method_map(
            viewset,
            {
                method: action
                for method, action in method_map.items()
                if method != "put"
            },
        )
