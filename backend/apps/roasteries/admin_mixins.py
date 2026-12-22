from django.contrib import messages
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404, HttpResponseNotAllowed, HttpResponseRedirect
from django.urls import path, reverse


class PartnershipRequestReviewMixin:
    """Django admin view for a partnership request: read-only data + accept/reject."""

    change_form_template = "admin/partnership_request_change_form.html"
    approve_service = None
    reject_service = None

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def get_urls(self):
        opts = self.model._meta
        urls = [
            path(
                "<path:object_id>/approve/",
                self.admin_site.admin_view(self.approve_view),
                name=f"{opts.app_label}_{opts.model_name}_approve",
            ),
            path(
                "<path:object_id>/reject/",
                self.admin_site.admin_view(self.reject_view),
                name=f"{opts.app_label}_{opts.model_name}_reject",
            ),
        ]
        return urls + super().get_urls()

    def _decide(self, request, object_id, service, success_message):
        obj = self.get_object(request, object_id)
        if obj is None:
            raise Http404
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        try:
            service(partnership_request=obj, reviewer=request.user)
        except DjangoValidationError as error:
            self.message_user(request, " ".join(error.messages), messages.ERROR)
        else:
            self.message_user(request, success_message, messages.SUCCESS)
        opts = self.model._meta
        return HttpResponseRedirect(
            reverse(
                f"admin:{opts.app_label}_{opts.model_name}_change",
                args=[object_id],
            )
        )

    def approve_view(self, request, object_id):
        return self._decide(
            request,
            object_id,
            self.approve_service,
            "درخواست همکاری قبول شد.",
        )

    def reject_view(self, request, object_id):
        return self._decide(
            request,
            object_id,
            self.reject_service,
            "درخواست همکاری رد شد.",
        )
