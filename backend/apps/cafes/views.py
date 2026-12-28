import csv
import io
import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import F, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.utils.encoders import JSONEncoder as DRFJSONEncoder
from rest_framework.views import APIView

from apps.roasteries.api_errors import run_service
from apps.roasteries.models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryWishlistItem,
)
from apps.roasteries.serializers import (
    CafeRoasteryOrderCreateSerializer,
    CartItemCreateSerializer,
    CartItemUpdateSerializer,
    RoasteryCartItemSerializer,
    RoasteryCartSerializer,
    RoasteryPurchaseOrderSerializer,
    RoasteryWishlistItemSerializer,
    WishlistItemCreateSerializer,
)
from apps.roasteries.services import (
    add_to_cart as add_to_roastery_cart,
    cancel_buyer_order as cancel_roastery_buyer_order,
    place_order as place_roastery_order,
    set_cart_item_quantity as set_roastery_cart_item_quantity,
)

from .models import (
    Addon,
    AddonRecipeItem,
    Cafe,
    CafeEmployee,
    CafeEmployeeActivity,
    CafeInvoice,
    CafeShift,
    DigitalMenuSettings,
    DigitalMenuPublication,
    Expense,
    ExpenseCategory,
    CafeProduct,
    CafeProductAddon,
    CafeProductCompanionGroup,
    CafeCart,
    CompanionGroup,
    CompanionGroupOption,
    CafeCartItem,
    CafeOrder,
    CafeTable,
    Ingredient,
    InventoryTransaction,
    CafeOperationalSettings,
    CafePartnershipRequest,
    MenuPriceProposal,
    ProductCategory,
    ProductRecipeItem,
    PurchaseReceipt,
    RecipeImportJob,
    RecipeImportRow,
    Supplier,
)
from .serializers import (
    RecipeImportJobSerializer,
    RecipeImportRowSerializer,
    RecipeImportRowUpdateSerializer,
    AddonRecipeItemSerializer,
    AddonSerializer,
    CafeOperationalSettingsSerializer,
    CafePaymentMethodSerializer,
    CafePaymentMethodsUpdateSerializer,
    CafeSettingsSerializer,
    CafeEmployeeActivitySerializer,
    CafeEmployeeCreateSerializer,
    CafeEmployeeInviteAcceptSerializer,
    CafeEmployeeSerializer,
    CafeEmployeeUpdateSerializer,
    CafePartnershipRequestCreateSerializer,
    CafePartnershipRequestSerializer,
    CafeProductAddonSerializer,
    CafeProductCompanionGroupSerializer,
    CafeProductSerializer,
    BulkProductUpdateSerializer,
    CompanionGroupOptionSerializer,
    CompanionGroupSerializer,
    CafeSerializer,
    CafeTableSerializer,
    DigitalMenuSettingsSerializer,
    IngredientSerializer,
    InventoryTransactionCreateSerializer,
    MenuPriceProposalReviewSerializer,
    MenuPriceProposalSerializer,
    InventoryTransactionSerializer,
    PurchaseReceiptCreateSerializer,
    PurchaseReceiptSerializer,
    PurchaseReceiptVoidSerializer,
    SupplierSerializer,
    serialize_supply_order,
    PublicCafeOrderCreateSerializer,
    ProductCategorySerializer,
    ProductRecipeItemSerializer,
    CafeCartSerializer,
    CafeOrderPaymentSerializer,
    CafeOrderSerializer,
    CafeInvoiceCreateSerializer,
    CafeInvoiceItemCreateSerializer,
    CafeInvoiceItemSerializer,
    CafeInvoiceItemUpdateSerializer,
    CafeInvoicePaymentSerializer,
    CafeInvoiceRefundCreateSerializer,
    CafeInvoiceRefundSerializer,
    CafeInvoiceSerializer,
    CafeInvoiceUpdateSerializer,
    CafeInvoiceVoidSerializer,
    CafeOrderStatusUpdateSerializer,
    CafeShiftCloseSerializer,
    CafeShiftCreateSerializer,
    CafeShiftSerializer,
    ExpenseCategorySerializer,
    ExpenseSerializer,
    CartAddItemSerializer,
    CartItemQuantitySerializer,
    CartItemRemoveSerializer,
    OrderSessionTokenSerializer,
    PlaceOrderSerializer,
    PublicCafeMenuSerializer,
    PublicTableSerializer,
)
from .services import (
    accept_cafe_employee_invitation,
    active_digital_menu_publication,
    build_employee_invitation_link,
    digital_menu_public_payload,
    publish_digital_menu,
    unpublish_digital_menu,
    deactivate_cafe_employee_membership,
    deactivate_companion_group,
    _range_datetimes,
    archive_product,
    build_addon_cost_preview,
    build_dashboard_data,
    build_expense_report,
    build_product_cost_preview,
    bump_addon_recipe_version,
    bump_product_recipe_version,
    build_inventory_report,
    build_menu_qr_png,
    build_payment_report,
    build_product_sales_report,
    build_profitability_report,
    build_sales_report,
    build_shifts_report,
    bulk_update_cafe_products,
    build_recipe_library,
    commit_recipe_import_job,
    create_recipe_import_job,
    import_product_recipes,
    update_recipe_import_row,
    validate_recipe_import_job,
    build_table_qr_png,
    build_cafe_settings_payload,
    close_cafe_shift,
    confirm_roastery_order_delivery,
    deactivate_addon,
    deactivate_expense_category,
    deactivate_ingredient,
    deactivate_table,
    ensure_category_has_no_products,
    ensure_cafe_payment_methods,
    ensure_not_last_manager,
    finalize_cafe_shift,
    get_cafe_employee_invitation,
    get_cafe_operational_settings,
    set_cafe_payment_methods,
    update_cafe_operational_settings,
    update_cafe_settings,
    open_cafe_shift,
    parse_date_range,
    public_menu,
    create_public_cafe_order,
    accept_cafe_order,
    add_cafe_invoice_item,
    checkout_cafe_invoice,
    create_manual_cafe_invoice,
    create_purchase_receipt,
    deactivate_supplier,
    record_inventory_transaction,
    refund_cafe_invoice,
    resend_employee_invitation,
    review_menu_price_proposal,
    revoke_cafe_employee_sessions,
    update_cafe_employee,
    remove_cafe_invoice_item,
    rotate_table_qr_token,
    run_idempotent,
    update_cafe_invoice,
    update_cafe_invoice_item,
    void_cafe_invoice,
    add_cart_item,
    advance_cafe_order_status,
    cart_for_session,
    open_cart,
    order_for_session,
    place_cafe_order,
    remove_cart_item,
    set_cafe_order_payment,
    set_cart_item_quantity,
    table_by_qr_token,
    table_qr_url,
    void_expense,
    void_purchase_receipt,
)


def _csv_export_requested(request):
    export = request.query_params.get("export")
    if not export:
        return False
    if export.lower() != "csv":
        raise ValidationError({"export": "فقط خروجی csv پشتیبانی می‌شود."})
    return True


def _csv_cell(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    text = str(value)
    if isinstance(value, str) and text[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return f"'{text}"
    return text


def _csv_response(*, filename, headers, rows):
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_csv_cell(value) for value in row])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


class CafeAccessMixin:
    """Resolves the cafe from the URL slug and the caller's membership in it."""

    membership = None
    write_roles = frozenset({CafeEmployee.Role.MANAGER})
    read_roles = None
    action_write_roles = {}
    action_read_roles = {}
    allow_without_open_shift_actions = frozenset()

    def can_write(self, membership):
        allowed = self.action_write_roles.get(self.action, self.write_roles)
        return membership.role in allowed

    def can_read(self, membership):
        allowed = self.action_read_roles.get(self.action, self.read_roles)
        return allowed is None or membership.role in allowed

    def _ensure_cashier_has_open_shift(self, membership, request):
        if membership.role != CafeEmployee.Role.CASHIER:
            return
        if self.action in self.allow_without_open_shift_actions:
            return
        has_open_shift = CafeShift.objects.filter(
            cafe=membership.cafe,
            cashier=request.user,
            status=CafeShift.Status.OPEN,
        ).exists()
        if not has_open_shift:
            raise PermissionDenied(
                "شیفت فعالی ندارید. برای دسترسی به پنل ابتدا شیفت خود را شروع کنید."
            )

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        membership = (
            CafeEmployee.objects.select_related("cafe")
            .filter(
                user=request.user,
                is_active=True,
                cafe__slug=self.kwargs["cafe_slug"],
            )
            .first()
        )
        if membership is None:
            raise PermissionDenied("شما عضو این کافه نیستید.")
        if membership.cafe.status != Cafe.Status.ACTIVE:
            raise PermissionDenied("این کافه فعال نیست.")

        is_write = request.method not in permissions.SAFE_METHODS
        if not is_write and not self.can_read(membership):
            raise PermissionDenied("دسترسی این بخش برای این نقش فعال نیست.")
        if is_write and not self.can_write(membership):
            raise PermissionDenied("فقط مدیر کافه یا نقش‌های مجاز می‌توانند این عملیات را انجام دهند.")

        self._ensure_cashier_has_open_shift(membership, request)
        self.membership = membership

    def get_serializer_context(self):
        # The browsable API builds a serializer while rendering error responses,
        # which happens before initial() has resolved the membership.
        context = super().get_serializer_context()
        if self.membership is not None:
            context["cafe"] = self.membership.cafe
        return context

    def _idempotent(self, action_name, callback):
        key = self.request.headers.get("Idempotency-Key")
        if key is None:
            key = self.request.META.get("HTTP_IDEMPOTENCY_KEY")

        def execute():
            response = callback()
            payload = json.loads(json.dumps(response.data, cls=DRFJSONEncoder))
            return payload, response.status_code

        payload, response_status, replayed = run_service(
            run_idempotent,
            cafe=self.membership.cafe,
            key=key,
            action=action_name,
            user=self.request.user,
            callback=execute,
        )
        response = Response(payload, status=response_status)
        if replayed:
            response["Idempotent-Replayed"] = "true"
        return response


class CafeWorkspaceListView(APIView):
    """Active cafe workspaces of the signed-in user, manager memberships first."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        memberships = list(
            CafeEmployee.objects.filter(
                user=request.user,
                is_active=True,
                cafe__status=Cafe.Status.ACTIVE,
            )
            .select_related("cafe")
            .order_by("id")
        )
        memberships.sort(key=lambda row: 0 if row.role == CafeEmployee.Role.MANAGER else 1)
        return Response(
            [
                {
                    "slug": membership.cafe.slug,
                    "name": membership.cafe.name,
                    "role": membership.role,
                }
                for membership in memberships
            ]
        )


class CafeViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = CafeSerializer

    @action(
        detail=False,
        methods=["get", "patch"],
        url_path="me",
        url_name="me",
    )
    def me(self, request, *args, **kwargs):
        """GET /cafe/<slug>/me/ for the profile, PATCH to edit it."""
        cafe = self.membership.cafe
        if request.method == "PATCH":
            serializer = self.get_serializer(cafe, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(cafe).data)


class CafeDigitalMenuSettingsViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Read and update the digital-menu settings of the authenticated cafe."""

    read_roles = {CafeEmployee.Role.MANAGER}
    write_roles = {CafeEmployee.Role.MANAGER}

    def _settings(self):
        settings_obj, _ = DigitalMenuSettings.objects.get_or_create(
            cafe=self.membership.cafe,
        )
        return settings_obj

    def retrieve(self, request, *args, **kwargs):
        return Response(DigitalMenuSettingsSerializer(self._settings()).data)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        settings_obj = self._settings()
        settings_obj = DigitalMenuSettings.objects.select_for_update().get(
            pk=settings_obj.pk
        )
        was_published = active_digital_menu_publication(self.membership.cafe) is not None
        serializer = DigitalMenuSettingsSerializer(
            settings_obj, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        requested_publish = serializer.validated_data.get("is_published")
        serializer.save()
        # Keep older clients that toggle is_published through the settings screen
        # on the same versioned path as the explicit publication endpoints. Also
        # repair a legacy row marked published without an active publication.
        should_publish = (requested_publish is True and not was_published) or (
            requested_publish is None
            and settings_obj.is_published
            and not was_published
        )
        if should_publish:
            publish_digital_menu(self.membership.cafe, user=request.user)
            settings_obj.refresh_from_db()
            serializer = DigitalMenuSettingsSerializer(settings_obj)
        elif requested_publish is False and was_published:
            unpublish_digital_menu(self.membership.cafe)
            settings_obj.refresh_from_db()
            serializer = DigitalMenuSettingsSerializer(settings_obj)
        return Response(serializer.data)

    def qr(self, request, *args, **kwargs):
        image = build_menu_qr_png(self.membership.cafe)
        response = HttpResponse(image, content_type="image/png")
        response["Cache-Control"] = "private, no-store"
        response["Content-Disposition"] = 'inline; filename="rinna-menu-qr.png"'
        return response


class CafeDigitalMenuPreviewViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Authenticated preview of the current menu draft, even before publication."""

    read_roles = {CafeEmployee.Role.MANAGER}
    write_roles = {CafeEmployee.Role.MANAGER}

    def retrieve(self, request, *args, **kwargs):
        return Response(PublicCafeMenuSerializer(public_menu(self.membership.cafe)).data)


class PublicCafeOrderViewSet(viewsets.ViewSet):
    """Anonymous order submission from a published menu; prices are server-owned."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-qr-write"

    def create(self, request, *args, **kwargs):
        cafe = get_object_or_404(
            Cafe, slug=kwargs["cafe_slug"], status=Cafe.Status.ACTIVE
        )
        serializer = PublicCafeOrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            create_public_cafe_order,
            cafe=cafe,
            **serializer.validated_data,
        )
        return Response(CafeOrderSerializer(order).data, status=status.HTTP_201_CREATED)


class CafeEmployeeViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    def get_queryset(self):
        return (
            CafeEmployee.objects.filter(cafe=self.membership.cafe)
            .select_related("user")
            .prefetch_related("invitations")
            .order_by("id")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CafeEmployeeCreateSerializer
        return CafeEmployeeSerializer

    def partial_update(self, request, *args, **kwargs):
        membership = self.get_object()
        serializer = CafeEmployeeUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = run_service(
            update_cafe_employee,
            membership=membership,
            actor=request.user,
            role=serializer.validated_data.get("role"),
            is_active=serializer.validated_data.get("is_active"),
        )
        return Response(CafeEmployeeSerializer(updated).data)

    def perform_destroy(self, instance):
        run_service(
            deactivate_cafe_employee_membership,
            membership=instance,
            actor=self.request.user,
        )

    @action(detail=True, methods=["post"], url_path="resend-invite")
    def resend_invite(self, request, *args, **kwargs):
        membership = self.get_object()
        invitation, token = run_service(
            resend_employee_invitation,
            membership=membership,
            actor=request.user,
        )
        return Response(
            {
                "employee_id": membership.pk,
                "invitation_token": token,
                "invitation_link": build_employee_invitation_link(token),
                "expires_at": invitation.expires_at.isoformat(),
            }
        )

    @action(detail=True, methods=["post"], url_path="revoke-sessions")
    def revoke_sessions(self, request, *args, **kwargs):
        membership = self.get_object()
        revoked = run_service(
            revoke_cafe_employee_sessions,
            membership=membership,
            actor=request.user,
        )
        return Response(
            {"detail": "نشست‌های این کارمند باطل شد.", "revoked": revoked}
        )


class CafeEmployeeActivityViewSet(CafeAccessMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = CafeEmployeeActivitySerializer
    read_roles = frozenset({CafeEmployee.Role.MANAGER})

    def get_queryset(self):
        queryset = CafeEmployeeActivity.objects.filter(
            cafe=self.membership.cafe
        ).select_related("actor", "membership__user")
        employee_id = self.request.query_params.get("employeeId")
        if employee_id:
            if not employee_id.isdigit():
                raise ValidationError({"employeeId": "شناسه کارمند معتبر نیست."})
            queryset = queryset.filter(membership_id=int(employee_id))
        return queryset


class CafeEmployeeInviteDetailView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth-login"

    def get(self, request, token):
        details = run_service(get_cafe_employee_invitation, token=token)
        return Response(details, status=status.HTTP_200_OK)


class AcceptCafeEmployeeInviteView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth-login"

    def post(self, request):
        serializer = CafeEmployeeInviteAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership, user = run_service(
            accept_cafe_employee_invitation,
            token=serializer.validated_data["token"],
            username=serializer.validated_data.get("username") or None,
            email=serializer.validated_data.get("email") or None,
            password=serializer.validated_data.get("password") or None,
        )
        from apps.accounts.views import build_token_payload

        payload = build_token_payload(user)
        payload["detail"] = "دعوت‌نامه پذیرفته شد و حساب فعال است."
        payload["cafe"] = {"slug": membership.cafe.slug, "role": membership.role}
        return Response(payload, status=status.HTTP_200_OK)


class CafeTableViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = CafeTableSerializer
    action_read_roles = {
        "open_invoices": frozenset(
            {
                CafeEmployee.Role.MANAGER,
                CafeEmployee.Role.CASHIER,
                CafeEmployee.Role.ACCOUNTANT,
            }
        )
    }

    def get_queryset(self):
        return CafeTable.objects.filter(cafe=self.membership.cafe).order_by(
            "table_number", "id"
        )

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        # Carts and orders keep pointing at the table, so the row stays.
        run_service(deactivate_table, table=instance)


    @action(detail=True, methods=["get"], url_path="qr")
    def qr(self, request, *args, **kwargs):
        """GET /cafe/<slug>/tables/<id>/qr/ returns the table's QR image."""
        table = self.get_object()
        response = HttpResponse(build_table_qr_png(table), content_type="image/png")
        response["Content-Disposition"] = (
            f'inline; filename="cafe-table-{table.table_number}-qr.png"'
        )
        return response

    @action(detail=True, methods=["post"], url_path="qr-rotate")
    def qr_rotate(self, request, *args, **kwargs):
        """POST /cafe/<slug>/tables/<id>/qr-rotate/ replaces the QR token."""
        table = run_service(rotate_table_qr_token, table=self.get_object())
        return Response(
            {"qr_token": str(table.qr_token), "qr_url": table_qr_url(table)}
        )

    @action(
        detail=True,
        methods=["get"],
        url_path="open-invoices",
        url_name="open-invoices",
    )
    def open_invoices(self, request, *args, **kwargs):
        table = self.get_object()
        invoices = (
            CafeInvoice.objects.filter(
                cafe=self.membership.cafe,
                order__table=table,
                status=CafeInvoice.Status.PENDING_PAYMENT,
            )
            .select_related("order", "shift", "created_by", "cancelled_by")
            .prefetch_related("items", "refunds", "order__items__addons")
            .order_by("-created_at")
        )
        return Response(CafeInvoiceSerializer(invoices, many=True).data)


class PublicCafePartnershipRequestViewSet(viewsets.ModelViewSet):
    """Signed-in user's cafe partnership request; only create and me are routed."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CafePartnershipRequestCreateSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-partnership-requests"

    def get_throttles(self):
        if self.action != "create":
            return []
        return super().get_throttles()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        partnership_request = serializer.save(applicant=request.user)
        return Response(
            {
                "request_id": partnership_request.id,
                "status": partnership_request.status,
                "detail": "درخواست همکاری کافه ثبت شد و در انتظار بررسی مدیر است.",
            },
            status=status.HTTP_201_CREATED,
        )

    def me(self, request):
        """GET /cafe/partnership-requests/me/ — the caller's latest request."""
        latest = (
            CafePartnershipRequest.objects.filter(applicant=request.user)
            .select_related("applicant", "reviewed_by")
            .order_by("-created_at", "-id")
            .first()
        )
        return Response(
            {
                "has_request": latest is not None,
                "request": (
                    CafePartnershipRequestSerializer(latest).data
                    if latest is not None
                    else None
                ),
            }
        )


class ProductCategoryViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = ProductCategorySerializer

    def get_queryset(self):
        return ProductCategory.objects.filter(cafe=self.membership.cafe)

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        run_service(ensure_category_has_no_products, category=instance)
        instance.delete()


def _parse_margin_percent(query_params):
    raw = query_params.get("margin")
    if raw is None or raw == "":
        return None
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        raise ValidationError({"margin": "درصد حاشیه سود معتبر نیست."})


class CafeProductViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = CafeProductSerializer

    def get_queryset(self):
        return (
            CafeProduct.objects.filter(cafe=self.membership.cafe)
            .select_related("category")
            .prefetch_related(
                "addon_links__addon",
                "companion_group_links__group",
            )
        )

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    @action(detail=True, methods=["get"], url_path="cost-preview", url_name="cost-preview")
    def cost_preview(self, request, *args, **kwargs):
        product = self.get_object()
        margin = _parse_margin_percent(request.query_params)
        data = run_service(
            build_product_cost_preview,
            product=product,
            margin_percent=margin,
        )
        return Response(data)

    @action(detail=False, methods=["post"], url_path="bulk", url_name="bulk")
    def bulk(self, request, *args, **kwargs):
        serializer = BulkProductUpdateSerializer(
            data=request.data, context={"cafe": self.membership.cafe}
        )
        serializer.is_valid(raise_exception=True)
        data = run_service(
            bulk_update_cafe_products,
            cafe=self.membership.cafe,
            payload=serializer.validated_data,
        )
        return Response(data)

    def perform_destroy(self, instance):
        archive_product(instance)


class AddonViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    serializer_class = AddonSerializer

    def get_queryset(self):
        return Addon.objects.filter(cafe=self.membership.cafe)

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    @action(detail=True, methods=["get"], url_path="cost-preview", url_name="cost-preview")
    def cost_preview(self, request, *args, **kwargs):
        addon = self.get_object()
        margin = _parse_margin_percent(request.query_params)
        data = run_service(
            build_addon_cost_preview,
            addon=addon,
            margin_percent=margin,
        )
        return Response(data)

    def perform_destroy(self, instance):
        deactivate_addon(instance)


class CafeProductAddonViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """The addons a product offers; the detail route is keyed by the addon id."""

    serializer_class = CafeProductAddonSerializer
    product = None
    lookup_field = "addon_id"
    lookup_url_kwarg = "addon_pk"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.product = get_object_or_404(
            CafeProduct, pk=self.kwargs["product_pk"], cafe=self.membership.cafe
        )

    def get_queryset(self):
        return CafeProductAddon.objects.filter(
            cafe_product=self.product
        ).select_related("addon")

    def get_serializer_context(self):
        # The browsable API builds a serializer while rendering error responses,
        # which happens before initial() has resolved the product.
        context = super().get_serializer_context()
        if self.product is not None:
            context["cafe_product"] = self.product
        return context

    def perform_create(self, serializer):
        serializer.save(cafe_product=self.product)


class CompanionGroupViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Cafe-level companion groups with selection bounds (DELETE = deactivate)."""

    serializer_class = CompanionGroupSerializer

    def get_queryset(self):
        return CompanionGroup.objects.filter(
            cafe=self.membership.cafe
        ).prefetch_related("options__addon")

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def perform_destroy(self, instance):
        deactivate_companion_group(instance)


class CompanionGroupOptionViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Addons offered as options of one companion group."""

    serializer_class = CompanionGroupOptionSerializer
    group = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.group = get_object_or_404(
            CompanionGroup, pk=self.kwargs["group_pk"], cafe=self.membership.cafe
        )

    def get_queryset(self):
        return CompanionGroupOption.objects.filter(group=self.group).select_related(
            "addon"
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.group is not None:
            context["companion_group"] = self.group
        return context

    def perform_create(self, serializer):
        serializer.save(group=self.group)


class CafeProductCompanionGroupViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Companion groups attached to one menu product."""

    serializer_class = CafeProductCompanionGroupSerializer
    product = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.product = get_object_or_404(
            CafeProduct, pk=self.kwargs["product_pk"], cafe=self.membership.cafe
        )

    def get_queryset(self):
        return CafeProductCompanionGroup.objects.filter(
            cafe_product=self.product
        ).select_related("group")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.product is not None:
            context["cafe_product"] = self.product
        return context

    def perform_create(self, serializer):
        serializer.save(cafe_product=self.product)


class PublicCafeMenuViewSet(viewsets.ModelViewSet):
    """The menu a customer sees; the manager workspace lives in the viewsets above."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-qr"
    serializer_class = PublicCafeMenuSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "cafe_slug"

    def get_queryset(self):
        return Cafe.objects.filter(status=Cafe.Status.ACTIVE)

    def retrieve(self, request, *args, **kwargs):
        cafe = self.get_object()
        publication = active_digital_menu_publication(cafe)
        if publication is None:
            raise NotFound("منوی این کافه منتشر نشده است.")
        return Response(
            digital_menu_public_payload(cafe, shape="old", publication=publication)
        )


class PublicCafeTableMenuView(viewsets.ModelViewSet):
    """The menu a guest gets after scanning the QR code of a table."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = PublicCafeMenuSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-qr"

    def get_queryset(self):
        # The table comes from the token in the URL, never from a list.
        return CafeTable.objects.none()

    def retrieve(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        publication = active_digital_menu_publication(table.cafe)
        if publication is None:
            raise NotFound("منوی این کافه منتشر نشده است.")
        payload = digital_menu_public_payload(
            table.cafe, shape="old", publication=publication
        )
        payload["table"] = PublicTableSerializer(table).data
        return Response(payload)


class PublicCafeMenuContractViewSet(viewsets.ModelViewSet):
    """Public menu in the contract shape, served from the published snapshot."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "cafe-qr"
    serializer_class = PublicCafeMenuSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "cafe_slug"

    def get_queryset(self):
        return Cafe.objects.filter(status=Cafe.Status.ACTIVE)

    def retrieve(self, request, *args, **kwargs):
        cafe = self.get_object()
        publication = active_digital_menu_publication(cafe)
        if publication is None:
            raise NotFound("منوی این کافه منتشر نشده است.")
        return Response(
            digital_menu_public_payload(cafe, shape="new", publication=publication)
        )


class CafeDigitalMenuPublicationViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Publish, unpublish and read simple scan statistics for the digital menu."""

    read_roles = {CafeEmployee.Role.MANAGER}
    write_roles = {CafeEmployee.Role.MANAGER}

    def create(self, request, *args, **kwargs):
        from django.conf import settings as django_settings

        note = request.data.get("note", "") if isinstance(request.data, dict) else ""
        if not isinstance(note, str):
            note = "" if note is None else str(note)
        publication = run_service(
            publish_digital_menu,
            cafe=self.membership.cafe,
            user=request.user,
            note=note,
        )
        return Response(
            {
                "is_published": True,
                "published_at": publication.published_at,
                "publication_version": publication.version,
                "public_url": f"{django_settings.FRONTEND_BASE_URL}/menu/{self.membership.cafe.slug}",
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"], url_path="unpublish", url_name="unpublish")
    def unpublish(self, request, *args, **kwargs):
        run_service(unpublish_digital_menu, cafe=self.membership.cafe)
        return Response({"is_published": False})

    @action(detail=False, methods=["get"], url_path="stats", url_name="stats")
    def stats(self, request, *args, **kwargs):
        publications = list(
            DigitalMenuPublication.objects.filter(cafe=self.membership.cafe)
            .defer("snapshot")
            .order_by("-version")
        )
        active_publication = active_digital_menu_publication(self.membership.cafe)
        active_id = active_publication.pk if active_publication is not None else None
        is_published = active_publication is not None
        payload = {
            "total_scans": sum(item.scan_count for item in publications),
            "is_published": is_published,
            "active_version": active_publication.version if active_publication else None,
            "publications": [
                {
                    "version": item.version,
                    "published_at": item.published_at,
                    "scan_count": item.scan_count,
                    "is_current": is_published and item.pk == active_id,
                }
                for item in publications
            ],
        }
        return Response(payload)


def _cart_response(cart, http_status=status.HTTP_200_OK):
    cart = (
        CafeCart.objects.select_related("table")
        .prefetch_related("items__addons__addon")
        .get(pk=cart.pk)
    )
    return Response(CafeCartSerializer(cart).data, status=http_status)


class TableQrGuestMixin:
    """Shared anonymous access and split read/write rate limits for guest QR views."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    read_throttle_scope = "cafe-qr"
    write_throttle_scope = "cafe-qr-write"

    @property
    def throttle_scope(self):
        if self.request and self.request.method in permissions.SAFE_METHODS:
            return self.read_throttle_scope
        return self.write_throttle_scope


class TableCartViewSet(TableQrGuestMixin, viewsets.ModelViewSet):
    """The guest cart of one table; each phone starts and reloads its own."""

    serializer_class = CafeCartSerializer
    queryset = CafeCart.objects.none()

    def create(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        cart = run_service(open_cart, table=table)
        return _cart_response(cart, status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        cart = run_service(
            cart_for_session,
            table=table,
            session_token=kwargs["session_token"],
        )
        return _cart_response(cart)


class TableCartItemViewSet(TableQrGuestMixin, viewsets.ModelViewSet):
    """Add, resize, or drop lines of the guest cart."""

    serializer_class = CafeCartSerializer
    queryset = CafeCartItem.objects.none()

    def create(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        serializer = CartAddItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        cart = run_service(
            cart_for_session,
            table=table,
            session_token=data["session_token"],
        )
        run_service(
            add_cart_item,
            cart=cart,
            product_id=data["cafe_product"],
            quantity=data["quantity"],
            addon_ids=data["addon_ids"],
        )
        return _cart_response(cart, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        serializer = CartItemQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        cart = run_service(
            cart_for_session, table=table, session_token=data["session_token"]
        )
        run_service(
            set_cart_item_quantity,
            cart=cart,
            item_id=kwargs["pk"],
            quantity=data["quantity"],
        )
        return _cart_response(cart)

    def destroy(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        serializer = CartItemRemoveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = run_service(
            cart_for_session,
            table=table,
            session_token=serializer.validated_data["session_token"],
        )
        run_service(remove_cart_item, cart=cart, item_id=kwargs["pk"])
        return _cart_response(cart)


class TableOrderViewSet(TableQrGuestMixin, viewsets.ModelViewSet):
    """Place and follow guest orders for one table."""

    serializer_class = CafeOrderSerializer
    queryset = CafeOrder.objects.none()

    def create(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        cart = run_service(
            cart_for_session, table=table, session_token=data["session_token"]
        )
        order = run_service(place_cafe_order, cart=cart, notes=data["notes"])
        return Response(
            CafeOrderSerializer(order).data, status=status.HTTP_201_CREATED
        )

    def retrieve(self, request, *args, **kwargs):
        table = run_service(table_by_qr_token, qr_token=kwargs["qr_token"])
        serializer = OrderSessionTokenSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            order_for_session,
            table=table,
            order_number=kwargs["order_number"],
            session_token=serializer.validated_data["session_token"],
        )
        return Response(CafeOrderSerializer(order).data)


class CafeInvoiceViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """POS invoices: manual open invoices, items, checkout, void and refunds."""

    serializer_class = CafeInvoiceSerializer
    write_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.CASHIER}
    )
    action_write_roles = {"refund": frozenset({CafeEmployee.Role.MANAGER})}

    def get_queryset(self):
        queryset = (
            CafeInvoice.objects.filter(cafe=self.membership.cafe)
            .select_related(
                "order", "order__table", "shift", "created_by", "cancelled_by"
            )
            .prefetch_related(
                "items__addons",
                "items__ingredient_snapshots",
                "refunds__items__invoice_item",
            )
        )
        invoice_status = self.request.query_params.get("status")
        if invoice_status:
            if invoice_status not in CafeInvoice.Status.values:
                raise ValidationError({"status": "وضعیت فاکتور معتبر نیست."})
            queryset = queryset.filter(status=invoice_status)
        raw_from = self.request.query_params.get("from")
        raw_to = self.request.query_params.get("to")
        if raw_from or raw_to:
            from_date, to_date = run_service(
                parse_date_range,
                query_params=self.request.query_params,
                cafe=self.membership.cafe,
            )
            start, end = _range_datetimes(from_date, to_date, self.membership.cafe)
            queryset = queryset.filter(created_at__gte=start, created_at__lt=end)
        cashier_id = self.request.query_params.get("cashierId")
        if cashier_id:
            if not cashier_id.isdigit():
                raise ValidationError({"cashierId": "شناسه صندوق‌دار معتبر نیست."})
            queryset = queryset.filter(shift__cashier_id=int(cashier_id))
        search = self.request.query_params.get("q")
        if search:
            search = search.strip()
            if search:
                queryset = queryset.filter(
                    Q(invoice_number__icontains=search)
                    | Q(order__order_number__icontains=search)
                    | Q(notes__icontains=search)
                )
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = CafeInvoiceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = run_service(
            create_manual_cafe_invoice,
            cafe=self.membership.cafe,
            user=request.user,
            **serializer.validated_data,
        )
        return Response(
            CafeInvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED
        )

    def partial_update(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = CafeInvoiceUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = run_service(
            update_cafe_invoice,
            invoice=invoice,
            user=request.user,
            **serializer.validated_data,
        )
        return Response(self.get_serializer(invoice).data)

    @action(detail=True, methods=["post"], url_path="items", url_name="items")
    def add_item(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = CafeInvoiceItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        item = run_service(
            add_cafe_invoice_item,
            invoice=invoice,
            product_id=data["cafe_product"],
            quantity=data["quantity"],
            addon_ids=data.get("addon_ids", []),
            notes=data.get("notes", ""),
        )
        return Response(
            CafeInvoiceItemSerializer(item).data, status=status.HTTP_201_CREATED
        )

    @action(
        detail=True,
        methods=["patch", "delete"],
        url_path="items/(?P<item_pk>[0-9]+)",
        url_name="item-detail",
    )
    def item_detail(self, request, *args, **kwargs):
        invoice = self.get_object()
        item_id = int(kwargs["item_pk"])
        if request.method == "DELETE":
            run_service(
                remove_cafe_invoice_item,
                invoice=invoice,
                item_id=item_id,
            )
            return Response(status=status.HTTP_204_NO_CONTENT)
        serializer = CafeInvoiceItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = run_service(
            update_cafe_invoice_item,
            invoice=invoice,
            item_id=item_id,
            **serializer.validated_data,
        )
        return Response(CafeInvoiceItemSerializer(item).data)

    @action(detail=True, methods=["post"], url_path="payments", url_name="payment")
    def payment(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = CafeInvoicePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        def callback():
            updated = run_service(
                checkout_cafe_invoice,
                invoice=invoice,
                user=request.user,
                payment_method=serializer.validated_data.get("payment_method"),
            )
            return Response(self.get_serializer(updated).data)

        return self._idempotent("invoice:checkout", callback)

    @action(detail=True, methods=["post"], url_path="checkout", url_name="checkout")
    def checkout(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = CafeInvoicePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        def callback():
            updated = run_service(
                checkout_cafe_invoice,
                invoice=invoice,
                user=request.user,
                payment_method=serializer.validated_data.get("payment_method"),
            )
            return Response(self.get_serializer(updated).data)

        return self._idempotent("invoice:checkout", callback)

    @action(detail=True, methods=["post"], url_path="void", url_name="void")
    def void(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = CafeInvoiceVoidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        def callback():
            updated = run_service(
                void_cafe_invoice,
                invoice=invoice,
                user=request.user,
                reason=serializer.validated_data["reason"],
            )
            return Response(self.get_serializer(updated).data)

        return self._idempotent("invoice:void", callback)

    @action(detail=True, methods=["post"], url_path="refunds", url_name="refund")
    def refund(self, request, *args, **kwargs):
        invoice = self.get_object()
        serializer = CafeInvoiceRefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        def callback():
            refund = run_service(
                refund_cafe_invoice,
                invoice=invoice,
                user=request.user,
                items=serializer.validated_data["items"],
                reason=serializer.validated_data.get("reason", ""),
                payment_method=serializer.validated_data.get("payment_method"),
            )
            return Response(
                CafeInvoiceRefundSerializer(refund).data,
                status=status.HTTP_201_CREATED,
            )

        return self._idempotent("invoice:refund", callback)


class CafeShiftViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Cashier shifts: open, list/read, close and finalize."""

    serializer_class = CafeShiftSerializer
    write_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.CASHIER}
    )
    action_write_roles = {"finalize": frozenset({CafeEmployee.Role.MANAGER})}
    allow_without_open_shift_actions = frozenset({"create", "current"})

    def get_queryset(self):
        queryset = (
            CafeShift.objects.filter(cafe=self.membership.cafe)
            .select_related("cashier", "closed_by", "finalized_by")
        )
        shift_status = self.request.query_params.get("status")
        if shift_status:
            if shift_status not in CafeShift.Status.values:
                raise ValidationError({"status": "وضعیت شیفت معتبر نیست."})
            queryset = queryset.filter(status=shift_status)
        raw_from = self.request.query_params.get("from")
        raw_to = self.request.query_params.get("to")
        if raw_from or raw_to:
            from_date, to_date = run_service(
                parse_date_range,
                query_params=self.request.query_params,
                cafe=self.membership.cafe,
            )
            start, end = _range_datetimes(from_date, to_date, self.membership.cafe)
            queryset = queryset.filter(started_at__gte=start, started_at__lt=end)
        cashier_id = self.request.query_params.get("cashierId")
        if cashier_id:
            if not cashier_id.isdigit():
                raise ValidationError({"cashierId": "شناسه صندوق‌دار معتبر نیست."})
            queryset = queryset.filter(cashier_id=int(cashier_id))
        return queryset

    @action(detail=False, methods=["get"], url_path="current", url_name="current")
    def current(self, request, *args, **kwargs):
        shift = (
            self.get_queryset()
            .filter(cashier=request.user, status=CafeShift.Status.OPEN)
            .first()
        )
        if shift is None:
            raise NotFound("شیفت بازی برای شما ثبت نشده است.")
        return Response(self.get_serializer(shift).data)

    def create(self, request, *args, **kwargs):
        serializer = CafeShiftCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shift = run_service(
            open_cafe_shift,
            cafe=self.membership.cafe,
            user=request.user,
            **serializer.validated_data,
        )
        return Response(
            CafeShiftSerializer(shift).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"], url_path="close", url_name="close")
    def close(self, request, *args, **kwargs):
        serializer = CafeShiftCloseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shift = run_service(
            close_cafe_shift,
            shift=self.get_object(),
            user=request.user,
            membership=self.membership,
            **serializer.validated_data,
        )
        return Response(self.get_serializer(shift).data)

    @action(detail=True, methods=["post"], url_path="finalize", url_name="finalize")
    def finalize(self, request, *args, **kwargs):
        shift = run_service(
            finalize_cafe_shift,
            shift=self.get_object(),
            user=request.user,
            membership=self.membership,
        )
        return Response(self.get_serializer(shift).data)


class ExpenseCategoryViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Operating-expense categories for one cafe; DELETE deactivates."""

    serializer_class = ExpenseCategorySerializer
    write_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    read_roles = write_roles

    def get_queryset(self):
        queryset = ExpenseCategory.objects.filter(cafe=self.membership.cafe)
        active = self.request.query_params.get("active")
        if active is not None:
            if active.lower() == "true":
                queryset = queryset.filter(is_active=True)
            elif active.lower() == "false":
                queryset = queryset.filter(is_active=False)
            else:
                raise ValidationError(
                    {"active": "مقدار فیلتر وضعیت فعال بودن معتبر نیست."}
                )
        return queryset

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def destroy(self, request, *args, **kwargs):
        deactivate_expense_category(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExpenseViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Operating expenses; editable until voided, and voided without deletion."""

    serializer_class = ExpenseSerializer
    write_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    read_roles = write_roles

    def get_queryset(self):
        queryset = Expense.objects.filter(cafe=self.membership.cafe).select_related(
            "category", "created_by", "voided_by"
        )
        raw_from = self.request.query_params.get("from")
        raw_to = self.request.query_params.get("to")
        if raw_from or raw_to:
            from_date, to_date = run_service(
                parse_date_range,
                query_params=self.request.query_params,
                cafe=self.membership.cafe,
            )
            queryset = queryset.filter(
                spent_at__gte=from_date, spent_at__lt=to_date
            )
        category_id = self.request.query_params.get("categoryId")
        if category_id:
            if not category_id.isdigit():
                raise ValidationError({"categoryId": "شناسه دسته هزینه معتبر نیست."})
            queryset = queryset.filter(category_id=int(category_id))
        return queryset

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe, created_by=self.request.user)

    @action(detail=True, methods=["post"], url_path="void", url_name="void")
    def void(self, request, *args, **kwargs):
        expense = run_service(
            void_expense, expense=self.get_object(), user=request.user
        )
        return Response(self.get_serializer(expense).data)


class CafeDashboardViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Manager dashboard for one cafe; defaults to today."""

    serializer_class = CafeInvoiceSerializer
    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )

    def list(self, request, *args, **kwargs):
        from_date, to_date = run_service(
            parse_date_range,
            query_params=request.query_params,
            default_days=1,
            cafe=self.membership.cafe,
        )
        data = build_dashboard_data(self.membership.cafe, from_date, to_date)
        data["latest_invoices"] = CafeInvoiceSerializer(
            data.pop("latest_invoices"), many=True
        ).data
        data["low_stock_ingredients"] = IngredientSerializer(
            data.pop("low_stock_ingredients"), many=True
        ).data
        return Response(data)


class CafeReportViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Sales, product, payment, expense, shift and inventory reports."""

    serializer_class = CafeInvoiceSerializer
    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )

    def _range(self):
        return run_service(
            parse_date_range,
            query_params=self.request.query_params,
            default_days=30,
            cafe=self.membership.cafe,
        )

    @action(detail=False, methods=["get"], url_path="sales", url_name="sales")
    def sales(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        group_by = request.query_params.get("groupBy", "day")
        data = run_service(
            build_sales_report,
            cafe=self.membership.cafe,
            from_date=from_date,
            to_date=to_date,
            group_by=group_by,
        )
        if _csv_export_requested(request):
            return _csv_response(
                filename=f"cafe-sales-{data['from']}-{data['to']}.csv",
                headers=["دوره", "تعداد فاکتور", "فروش"],
                rows=[
                    [bucket["period"], bucket["invoice_count"], bucket["revenue"]]
                    for bucket in data["buckets"]
                ],
            )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="products", url_name="products")
    def products(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        sort_by = request.query_params.get("sort", "quantity")
        data = run_service(
            build_product_sales_report,
            cafe=self.membership.cafe,
            from_date=from_date,
            to_date=to_date,
            sort_by=sort_by,
        )
        if _csv_export_requested(request):
            return _csv_response(
                filename=f"cafe-products-{data['from']}-{data['to']}.csv",
                headers=["شناسه محصول", "نام محصول", "تعداد فروش", "درآمد"],
                rows=[
                    [
                        item["cafe_product_id"],
                        item["product_title"],
                        item["quantity"],
                        item["revenue"],
                    ]
                    for item in data["products"]
                ],
            )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="profitability", url_name="profitability")
    def profitability(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        sort_by = request.query_params.get("sort", "revenue")
        data = run_service(
            build_profitability_report,
            cafe=self.membership.cafe,
            from_date=from_date,
            to_date=to_date,
            sort_by=sort_by,
        )
        if _csv_export_requested(request):
            return _csv_response(
                filename=f"cafe-profitability-{data['from']}-{data['to']}.csv",
                headers=[
                    "شناسه محصول",
                    "نام محصول",
                    "تعداد",
                    "درآمد",
                    "هزینه",
                    "سود ناخالص",
                    "درصد حاشیه سود",
                ],
                rows=[
                    [
                        item["cafe_product_id"],
                        item["product_title"],
                        item["quantity"],
                        item["revenue"],
                        item["cost"],
                        item["gross_profit"],
                        item["gross_margin_percent"],
                    ]
                    for item in data["products"]
                ],
            )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="inventory", url_name="inventory")
    def inventory(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        data = build_inventory_report(self.membership.cafe, from_date, to_date)
        if _csv_export_requested(request):
            return _csv_response(
                filename=f"cafe-inventory-{data['from']}-{data['to']}.csv",
                headers=[
                    "شناسه ماده اولیه",
                    "نام",
                    "واحد",
                    "موجودی فعلی",
                    "حد هشدار",
                    "میانگین هزینه",
                    "ورودی",
                    "خروجی",
                    "تغییر خالص",
                    "کمبود موجودی",
                    "فعال",
                ],
                rows=[
                    [
                        item["ingredient_id"],
                        item["name"],
                        item["unit"],
                        item["current_stock"],
                        item["low_stock_threshold"],
                        item["average_cost"],
                        item["total_in"],
                        item["total_out"],
                        item["net_change"],
                        item["is_low_stock"],
                        item["is_active"],
                    ]
                    for item in data["items"]
                ],
            )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="payments", url_name="payments")
    def payments(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        data = build_payment_report(self.membership.cafe, from_date, to_date)
        if _csv_export_requested(request):
            rows = [
                [method, entry["count"], entry["total"]]
                for method, entry in data["payment_breakdown"].items()
            ]
            rows.append(["جمع", data["invoice_count"], data["total"]])
            return _csv_response(
                filename=f"cafe-payments-{data['from']}-{data['to']}.csv",
                headers=["روش پرداخت", "تعداد فاکتور", "مبلغ"],
                rows=rows,
            )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="expenses", url_name="expenses")
    def expenses(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        raw_category = request.query_params.get("categoryId")
        category_id = None
        if raw_category:
            if not raw_category.isdigit():
                raise ValidationError({"categoryId": "شناسه دسته هزینه معتبر نیست."})
            category_id = int(raw_category)
        data = run_service(
            build_expense_report,
            cafe=self.membership.cafe,
            from_date=from_date,
            to_date=to_date,
            category_id=category_id,
        )
        if _csv_export_requested(request):
            return _csv_response(
                filename=f"cafe-expenses-{data['from']}-{data['to']}.csv",
                headers=["دسته هزینه", "مبلغ", "تعداد"],
                rows=[
                    [item["category_name"], item["total"], item["count"]]
                    for item in data["categories"]
                ],
            )
        return Response(data)

    @action(detail=False, methods=["get"], url_path="shifts", url_name="shifts")
    def shifts(self, request, *args, **kwargs):
        from_date, to_date = self._range()
        raw_cashier = request.query_params.get("cashierId")
        cashier_id = None
        if raw_cashier:
            if not raw_cashier.isdigit():
                raise ValidationError({"cashierId": "شناسه صندوق‌دار معتبر نیست."})
            cashier_id = int(raw_cashier)
        data = run_service(
            build_shifts_report,
            cafe=self.membership.cafe,
            from_date=from_date,
            to_date=to_date,
            cashier_id=cashier_id,
        )
        if _csv_export_requested(request):
            return _csv_response(
                filename=f"cafe-shifts-{data['from']}-{data['to']}.csv",
                headers=[
                    "شناسه شیفت",
                    "صندوق‌دار",
                    "وضعیت",
                    "برچسب صندوق",
                    "نقد ابتدای شیفت",
                    "شروع",
                    "پایان",
                    "نقد مورد انتظار",
                    "نقد شمارش‌شده",
                    "مغایرت نقد",
                    "فروش کل",
                    "تعداد فاکتور",
                ],
                rows=[
                    [
                        item["id"],
                        item["cashier_name"],
                        item["status"],
                        item["register_label"],
                        item["opening_cash"],
                        item["started_at"],
                        item["closed_at"],
                        item["expected_cash"],
                        item["counted_cash"],
                        item["cash_variance"],
                        item["total_sales"],
                        item["invoice_count"],
                    ]
                    for item in data["shifts"]
                ],
            )
        return Response(data)


class RecipeImportView(CafeAccessMixin, APIView):
    """Import recipe lines for cafe products from an XLSX file."""

    action = "import"

    def post(self, request, *args, **kwargs):
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "فایل اکسل را انتخاب کنید."})
        data = run_service(
            import_product_recipes,
            cafe=self.membership.cafe,
            excel_file=upload,
        )
        return Response(data, status=status.HTTP_200_OK)


class RecipeImportJobViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Staged recipe workbook imports: upload, inspect, validate and commit."""

    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    write_roles = frozenset({CafeEmployee.Role.MANAGER})

    def get_queryset(self):
        return RecipeImportJob.objects.filter(
            cafe=self.membership.cafe
        ).prefetch_related("rows__product", "rows__ingredient")

    def create(self, request, *args, **kwargs):
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "فایل اکسل را انتخاب کنید."})
        job = run_service(
            create_recipe_import_job,
            cafe=self.membership.cafe,
            user=request.user,
            excel_file=upload,
        )
        job = self.get_queryset().get(pk=job.pk)
        return Response(
            RecipeImportJobSerializer(job).data,
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, pk=None, *args, **kwargs):
        job = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(RecipeImportJobSerializer(job).data)

    def validate(self, request, pk=None, *args, **kwargs):
        job = get_object_or_404(self.get_queryset(), pk=pk)
        job = run_service(validate_recipe_import_job, job=job)
        job = self.get_queryset().get(pk=job.pk)
        return Response(RecipeImportJobSerializer(job).data)

    def commit(self, request, pk=None, *args, **kwargs):
        job = get_object_or_404(self.get_queryset(), pk=pk)
        job = run_service(commit_recipe_import_job, job=job, user=request.user)
        job = self.get_queryset().get(pk=job.pk)
        return Response(RecipeImportJobSerializer(job).data)


class RecipeImportRowViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Extracted rows of one import job; managers may edit unresolved rows."""

    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    write_roles = frozenset({CafeEmployee.Role.MANAGER})

    def _get_job(self, job_pk):
        return get_object_or_404(
            RecipeImportJob.objects.filter(cafe=self.membership.cafe),
            pk=job_pk,
        )

    def list(self, request, job_pk=None, *args, **kwargs):
        job = self._get_job(job_pk)
        rows = job.rows.select_related("product", "ingredient").order_by(
            "row_number", "id"
        )
        status_value = request.query_params.get("status")
        if status_value:
            rows = rows.filter(status=status_value)
        return Response(RecipeImportRowSerializer(rows, many=True).data)

    def partial_update(self, request, job_pk=None, pk=None, *args, **kwargs):
        job = self._get_job(job_pk)
        row = get_object_or_404(job.rows.all(), pk=pk)
        serializer = RecipeImportRowUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = run_service(
            update_recipe_import_row,
            job=job,
            row=row,
            data=serializer.validated_data,
        )
        return Response(RecipeImportRowSerializer(row).data)


class RecipeLibraryView(CafeAccessMixin, APIView):
    """Recipe library of the cafe: products with their recipe lines."""

    action = "library"
    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )

    def get(self, request, *args, **kwargs):
        data = run_service(
            build_recipe_library,
            cafe=self.membership.cafe,
            query_params=request.query_params,
        )
        return Response(data)


class CafeOrderViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Orders of one cafe; the manager moves them forward and records cash."""

    serializer_class = CafeOrderSerializer
    # Cashiers may read the order queue before opening a shift; every write
    # action still requires an open shift.
    allow_without_open_shift_actions = frozenset({"list", "retrieve"})
    action_write_roles = {
        action: frozenset({CafeEmployee.Role.MANAGER, CafeEmployee.Role.CASHIER})
        for action in ("accept", "reject", "payment", "change_status")
    }

    def get_queryset(self):
        queryset = (
            CafeOrder.objects.filter(cafe=self.membership.cafe)
            .select_related("table")
            .prefetch_related("items__addons")
        )
        order_status = self.request.query_params.get("status")
        if order_status:
            if order_status not in CafeOrder.Status.values:
                raise ValidationError({"status": "وضعیت سفارش معتبر نیست."})
            queryset = queryset.filter(status=order_status)
        shift_id = self.request.query_params.get("shiftId")
        if shift_id:
            if not shift_id.isdigit():
                raise ValidationError({"shiftId": "شناسه شیفت معتبر نیست."})
            queryset = queryset.filter(shift_id=int(shift_id))
        return queryset

    @action(detail=True, methods=["post"], url_path="accept", url_name="accept")
    def accept(self, request, *args, **kwargs):
        invoice = run_service(
            accept_cafe_order, order=self.get_object(), user=request.user
        )
        return Response(CafeInvoiceSerializer(invoice).data)

    @action(detail=True, methods=["post"], url_path="reject", url_name="reject")
    def reject(self, request, *args, **kwargs):
        order = run_service(
            advance_cafe_order_status,
            order=self.get_object(),
            new_status=CafeOrder.Status.REJECTED,
            user=request.user,
        )
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"], url_path="status", url_name="status")
    def change_status(self, request, *args, **kwargs):
        serializer = CafeOrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            advance_cafe_order_status,
            order=self.get_object(),
            new_status=serializer.validated_data["status"],
            user=request.user,
        )
        return Response(self.get_serializer(order).data)

    @action(detail=True, methods=["post"], url_path="payment", url_name="payment")
    def payment(self, request, *args, **kwargs):
        serializer = CafeOrderPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            set_cafe_order_payment,
            order=self.get_object(),
            paid=serializer.validated_data["paid"],
            user=request.user,
            payment_method=serializer.validated_data.get("payment_method"),
        )
        return Response(self.get_serializer(order).data)


class CafeRoasteryCartViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Active roastery carts for a cafe; all staff can read, only managers modify."""

    serializer_class = RoasteryCartSerializer

    def get_queryset(self):
        return (
            RoasteryCart.objects.filter(
                cafe=self.membership.cafe, status=RoasteryCart.Status.ACTIVE
            )
            .select_related("roastery")
            .prefetch_related("items__roastery_product_variant__roastery_product")
            .order_by("-created_at")
        )

    @action(detail=False, methods=["post"], url_path="items")
    def add_item(self, request, *args, **kwargs):
        serializer = CartItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = run_service(
            add_to_roastery_cart,
            user=request.user,
            cafe=self.membership.cafe,
            **serializer.validated_data,
        )
        return Response(
            RoasteryCartSerializer(cart).data, status=status.HTTP_201_CREATED
        )


class CafeRoasteryCartItemViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Update or remove items inside a cafe's active roastery cart."""

    serializer_class = RoasteryCartItemSerializer

    def get_queryset(self):
        return RoasteryCartItem.objects.filter(
            cart__cafe=self.membership.cafe,
            cart__status=RoasteryCart.Status.ACTIVE,
        ).select_related("cart__roastery", "roastery_product_variant")

    def partial_update(self, request, *args, **kwargs):
        item = self.get_object()
        serializer = CartItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run_service(
            set_roastery_cart_item_quantity,
            item=item,
            **serializer.validated_data,
        )
        return Response(RoasteryCartSerializer(item.cart).data)

    def destroy(self, request, *args, **kwargs):
        item = self.get_object()
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CafeRoasteryWishlistViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Products the cafe's staff saved; all staff read, only managers modify."""

    serializer_class = RoasteryWishlistItemSerializer

    def get_queryset(self):
        return (
            RoasteryWishlistItem.objects.filter(
                cafe=self.membership.cafe,
                roastery_product__publication_status=RoasteryProduct.PublicationStatus.PUBLISHED,
                roastery_product__roastery__status=Roastery.Status.ACTIVE,
            )
            .select_related("roastery_product__roastery")
            .prefetch_related(
                Prefetch(
                    "roastery_product__variants",
                    queryset=RoasteryProductVariant.objects.filter(is_active=True),
                    to_attr="active_variants",
                )
            )
        )

    def create(self, request, *args, **kwargs):
        serializer = WishlistItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.validated_data["roastery_product"]
        item, created = RoasteryWishlistItem.objects.get_or_create(
            cafe=self.membership.cafe, roastery_product=product
        )
        return Response(
            RoasteryWishlistItemSerializer(self._reload(item)).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def destroy_by_product(self, request, product_id=None, *args, **kwargs):
        RoasteryWishlistItem.objects.filter(
            cafe=self.membership.cafe, roastery_product_id=product_id
        ).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _reload(self, item):
        return self.get_queryset().get(pk=item.pk)


class CafeRoasteryOrderViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Roastery purchase orders placed by a cafe."""

    serializer_class = RoasteryPurchaseOrderSerializer

    def get_queryset(self):
        return (
            RoasteryPurchaseOrder.objects.filter(cafe=self.membership.cafe)
            .select_related("roastery")
            .prefetch_related("items")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CafeRoasteryOrderCreateSerializer
        return RoasteryPurchaseOrderSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(
            place_roastery_order,
            user=request.user,
            **serializer.validated_data,
        )
        return Response(
            RoasteryPurchaseOrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, *args, **kwargs):
        order = run_service(
            cancel_roastery_buyer_order,
            order=self.get_object(),
            user=request.user,
        )
        return Response(RoasteryPurchaseOrderSerializer(order).data)


class IngredientViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Raw materials in a cafe's inventory; DELETE deactivates instead of erasing."""

    serializer_class = IngredientSerializer

    def get_queryset(self):
        queryset = Ingredient.objects.filter(cafe=self.membership.cafe)
        low_stock = self.request.query_params.get("low_stock")
        if low_stock is not None:
            if low_stock.lower() == "true":
                queryset = queryset.filter(current_stock__lte=F("low_stock_threshold"))
            elif low_stock.lower() == "false":
                queryset = queryset.filter(current_stock__gt=F("low_stock_threshold"))
            else:
                raise ValidationError({"low_stock": "مقدار فیلتر کمبود موجودی معتبر نیست."})
        active = self.request.query_params.get("active")
        if active is not None:
            if active.lower() == "true":
                queryset = queryset.filter(is_active=True)
            elif active.lower() == "false":
                queryset = queryset.filter(is_active=False)
            else:
                raise ValidationError({"active": "مقدار فیلتر وضعیت فعال بودن معتبر نیست."})
        return queryset

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def destroy(self, request, *args, **kwargs):
        deactivate_ingredient(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class InventoryTransactionViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Immutable inventory ledger for one cafe; manual POST supports purchase, waste, adjustment."""

    serializer_class = InventoryTransactionSerializer

    def get_queryset(self):
        queryset = InventoryTransaction.objects.filter(
            cafe=self.membership.cafe
        ).select_related("ingredient", "order", "purchase_receipt")
        ingredient_id = self.request.query_params.get("ingredient")
        if ingredient_id:
            if not ingredient_id.isdigit():
                raise ValidationError({"ingredient": "شناسه ماده اولیه معتبر نیست."})
            queryset = queryset.filter(ingredient_id=int(ingredient_id))
        tx_type = self.request.query_params.get("type")
        if tx_type:
            if tx_type not in InventoryTransaction.TransactionType.values:
                raise ValidationError({"type": "نوع گردش انبار معتبر نیست."})
            queryset = queryset.filter(transaction_type=tx_type)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return InventoryTransactionCreateSerializer
        return InventoryTransactionSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tx = run_service(
            record_inventory_transaction,
            cafe=self.membership.cafe,
            user=request.user,
            **serializer.validated_data,
        )
        return Response(
            InventoryTransactionSerializer(tx).data,
            status=status.HTTP_201_CREATED,
        )


class SupplierViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Suppliers of one cafe; DELETE deactivates instead of erasing."""

    serializer_class = SupplierSerializer
    write_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    read_roles = write_roles

    def get_queryset(self):
        queryset = Supplier.objects.filter(cafe=self.membership.cafe)
        active = self.request.query_params.get("active")
        if active is not None:
            if active.lower() == "true":
                queryset = queryset.filter(is_active=True)
            elif active.lower() == "false":
                queryset = queryset.filter(is_active=False)
            else:
                raise ValidationError(
                    {"active": "مقدار فیلتر وضعیت فعال بودن معتبر نیست."}
                )
        search = self.request.query_params.get("q")
        if search:
            search = search.strip()
            if search:
                queryset = queryset.filter(
                    Q(name__icontains=search)
                    | Q(phone__icontains=search)
                    | Q(contact_name__icontains=search)
                )
        return queryset

    def perform_create(self, serializer):
        serializer.save(cafe=self.membership.cafe)

    def destroy(self, request, *args, **kwargs):
        deactivate_supplier(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class PurchaseReceiptViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Manual purchase receipts: atomic stock increase and weighted-average cost."""

    serializer_class = PurchaseReceiptSerializer
    write_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    read_roles = write_roles

    def get_queryset(self):
        queryset = (
            PurchaseReceipt.objects.filter(cafe=self.membership.cafe)
            .select_related("supplier", "created_by", "voided_by")
            .prefetch_related("items")
        )
        raw_from = self.request.query_params.get("from")
        raw_to = self.request.query_params.get("to")
        if raw_from or raw_to:
            from_date, to_date = run_service(
                parse_date_range,
                query_params=self.request.query_params,
                cafe=self.membership.cafe,
            )
            queryset = queryset.filter(
                purchased_at__gte=from_date, purchased_at__lt=to_date
            )
        supplier_id = self.request.query_params.get("supplierId")
        if supplier_id:
            if not supplier_id.isdigit():
                raise ValidationError(
                    {"supplierId": "شناسه تأمین‌کننده معتبر نیست."}
                )
            queryset = queryset.filter(supplier_id=int(supplier_id))
        receipt_status = self.request.query_params.get("status")
        if receipt_status:
            if receipt_status not in PurchaseReceipt.Status.values:
                raise ValidationError({"status": "وضعیت رسید خرید معتبر نیست."})
            queryset = queryset.filter(status=receipt_status)
        search = self.request.query_params.get("q")
        if search:
            search = search.strip()
            if search:
                queryset = queryset.filter(
                    Q(receipt_number__icontains=search)
                    | Q(notes__icontains=search)
                    | Q(supplier__name__icontains=search)
                )
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = PurchaseReceiptCreateSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        def callback():
            receipt = run_service(
                create_purchase_receipt,
                cafe=self.membership.cafe,
                supplier_id=data.get("supplier_id"),
                purchased_at=data.get("purchased_at"),
                due_date=data.get("due_date"),
                notes=data.get("notes", ""),
                lines=data["lines"],
                user=request.user,
            )
            return Response(
                PurchaseReceiptSerializer(receipt).data,
                status=status.HTTP_201_CREATED,
            )

        return self._idempotent("purchase_receipt:create", callback)

    @action(detail=True, methods=["post"], url_path="void", url_name="void")
    def void(self, request, *args, **kwargs):
        receipt = self.get_object()
        serializer = PurchaseReceiptVoidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        def callback():
            updated = run_service(
                void_purchase_receipt,
                receipt=receipt,
                user=request.user,
                reason=serializer.validated_data.get("reason", ""),
            )
            return Response(self.get_serializer(updated).data)

        return self._idempotent("purchase_receipt:void", callback)


class ProductRecipeItemViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Recipe lines for one cafe menu product."""

    serializer_class = ProductRecipeItemSerializer

    def _product(self):
        return get_object_or_404(
            CafeProduct,
            pk=self.kwargs["product_pk"],
            cafe=self.membership.cafe,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.membership is not None:
            context["product"] = self._product()
        return context

    def get_queryset(self):
        return ProductRecipeItem.objects.filter(
            cafe_product=self._product()
        ).select_related("ingredient__catalog_item")

    def perform_create(self, serializer):
        serializer.save(cafe_product=self._product())
        bump_product_recipe_version(self._product())

    def perform_update(self, serializer):
        serializer.save()
        bump_product_recipe_version(self._product())

    def perform_destroy(self, instance):
        product = self._product()
        instance.delete()
        bump_product_recipe_version(product)


class AddonRecipeItemViewSet(CafeAccessMixin, viewsets.ModelViewSet):
    """Recipe lines for one cafe menu addon."""

    serializer_class = AddonRecipeItemSerializer

    def _addon(self):
        return get_object_or_404(
            Addon,
            pk=self.kwargs["addon_pk"],
            cafe=self.membership.cafe,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.membership is not None:
            context["addon"] = self._addon()
        return context

    def get_queryset(self):
        return AddonRecipeItem.objects.filter(
            addon=self._addon()
        ).select_related("ingredient__catalog_item")

    def perform_create(self, serializer):
        serializer.save(addon=self._addon())
        bump_addon_recipe_version(self._addon())

    def perform_update(self, serializer):
        serializer.save()
        bump_addon_recipe_version(self._addon())

    def perform_destroy(self, instance):
        addon = self._addon()
        instance.delete()
        bump_addon_recipe_version(addon)


class CafeSupplyOrderViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Unified read-only view over roastery and distributor supply orders."""

    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    write_roles = read_roles

    def _parse_order_id(self, order_id):
        source, separator, raw_id = str(order_id).partition("-")
        if source not in {"roastery", "distributor"} or not separator or not raw_id.isdigit():
            raise NotFound("سفارش تأمین یافت نشد.")
        return source, int(raw_id)

    def _get_order(self, source, pk):
        if source == "roastery":
            return get_object_or_404(
                RoasteryPurchaseOrder, pk=pk, cafe=self.membership.cafe
            )
        from apps.commerce.models import DistributorOrder

        return get_object_or_404(
            DistributorOrder, pk=pk, cafe=self.membership.cafe
        )

    def _filter_queryset(self, queryset, status_field):
        raw_from = self.request.query_params.get("from")
        raw_to = self.request.query_params.get("to")
        errors = {}
        from_date = None
        to_date = None
        if raw_from:
            try:
                from_date = date.fromisoformat(raw_from)
            except ValueError:
                errors["from"] = "تاریخ شروع باید به شکل YYYY-MM-DD باشد."
        if raw_to:
            try:
                to_date = date.fromisoformat(raw_to)
            except ValueError:
                errors["to"] = "تاریخ پایان باید به شکل YYYY-MM-DD باشد."
        if errors:
            raise ValidationError(errors)
        status_value = self.request.query_params.get("status")
        if status_value:
            queryset = queryset.filter(**{status_field: status_value})
        cafe = self.membership.cafe
        if from_date:
            start, _ = _range_datetimes(from_date, from_date, cafe)
            queryset = queryset.filter(created_at__gte=start)
        if to_date:
            _, end = _range_datetimes(to_date, to_date + timedelta(days=1), cafe)
            queryset = queryset.filter(created_at__lt=end)
        return queryset

    def list(self, request, *args, **kwargs):
        from apps.commerce.models import DistributorOrder

        cafe = self.membership.cafe
        source_filter = request.query_params.get("source")
        if source_filter and source_filter not in {"roastery", "distributor"}:
            raise ValidationError(
                {"source": "منبع سفارش باید roastery یا distributor باشد."}
            )
        status_filter = request.query_params.get("status")
        if status_filter:
            if source_filter == "roastery":
                valid_statuses = list(RoasteryPurchaseOrder.Status.values)
            elif source_filter == "distributor":
                valid_statuses = list(DistributorOrder.Status.values)
            else:
                valid_statuses = list(
                    dict.fromkeys(
                        [
                            *RoasteryPurchaseOrder.Status.values,
                            *DistributorOrder.Status.values,
                        ]
                    )
                )
            if status_filter not in valid_statuses:
                raise ValidationError(
                    {
                        "status": (
                            "وضعیت نامعتبر است؛ مقادیر مجاز: "
                            + "، ".join(valid_statuses)
                        )
                    }
                )
        rows = []
        if source_filter in {None, "", "roastery"}:
            roastery_orders = self._filter_queryset(
                RoasteryPurchaseOrder.objects.filter(cafe=cafe)
                .select_related("roastery", "purchase_receipt")
                .prefetch_related("items")
                .order_by("-created_at"),
                "order_status",
            )
            rows.extend(
                serialize_supply_order("roastery", order)
                for order in roastery_orders
            )
        if source_filter in {None, "", "distributor"}:
            distributor_orders = self._filter_queryset(
                DistributorOrder.objects.filter(cafe=cafe)
                .select_related("distributor", "purchase_receipt")
                .prefetch_related("items")
                .order_by("-created_at"),
                "status",
            )
            rows.extend(
                serialize_supply_order("distributor", order)
                for order in distributor_orders
            )
        rows.sort(key=lambda row: row["created_at"], reverse=True)
        return Response(rows)

    def retrieve(self, request, *args, **kwargs):
        source, pk = self._parse_order_id(kwargs.get("order_id"))
        order = self._get_order(source, pk)
        return Response(serialize_supply_order(source, order))

    def confirm_delivery(self, request, *args, **kwargs):
        source, pk = self._parse_order_id(kwargs.get("order_id"))
        order = self._get_order(source, pk)
        if source == "roastery":
            updated = run_service(
                confirm_roastery_order_delivery,
                order=order,
                user=request.user,
            )
        else:
            from apps.commerce.serializers import DistributorOrderReceiptSerializer
            from apps.commerce.services import receive_distributor_order

            receipt_items = None
            if isinstance(request.data, dict) and "items" in request.data:
                serializer = DistributorOrderReceiptSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                receipt_items = serializer.validated_data["items"]
            updated = run_service(
                receive_distributor_order,
                order=order,
                user=request.user,
                items=receipt_items,
            )
        return Response(serialize_supply_order(source, updated))

    def cancel(self, request, *args, **kwargs):
        source, pk = self._parse_order_id(kwargs.get("order_id"))
        order = self._get_order(source, pk)
        if source == "roastery":
            updated = run_service(cancel_roastery_buyer_order, order=order)
        else:
            from apps.commerce.models import DistributorOrder
            from apps.commerce.services import transition_distributor_order

            if order.status not in {
                DistributorOrder.Status.PENDING,
                DistributorOrder.Status.ACCEPTED,
                DistributorOrder.Status.PROCESSING,
            }:
                raise ValidationError(
                    {"status": "این سفارش در وضعیت فعلی قابل لغو نیست."}
                )
            updated = run_service(
                transition_distributor_order,
                order=order,
                new_status=DistributorOrder.Status.CANCELLED,
                user=request.user,
            )
        return Response(serialize_supply_order(source, updated))


class CafeDistributorReturnViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Cafe return requests for one received distributor order."""

    read_roles = frozenset(
        {CafeEmployee.Role.MANAGER, CafeEmployee.Role.ACCOUNTANT}
    )
    write_roles = read_roles

    def _order(self, order_id):
        from apps.commerce.models import DistributorOrder

        source, separator, raw_id = str(order_id).partition("-")
        if source != "distributor" or not separator or not raw_id.isdigit():
            raise NotFound("سفارش توزیع‌کننده یافت نشد.")
        return get_object_or_404(
            DistributorOrder, pk=int(raw_id), cafe=self.membership.cafe
        )

    def list(self, request, order_id, *args, **kwargs):
        from apps.commerce.models import DistributorReturn
        from apps.commerce.serializers import DistributorReturnSerializer

        order = self._order(order_id)
        returns = (
            DistributorReturn.objects.filter(order=order, cafe=self.membership.cafe)
            .select_related("order", "cafe", "distributor", "requested_by", "reviewed_by")
            .prefetch_related("items__order_item")
            .order_by("-created_at", "-id")
        )
        return Response(DistributorReturnSerializer(returns, many=True).data)

    def create(self, request, order_id, *args, **kwargs):
        from apps.commerce.serializers import (
            DistributorReturnCreateSerializer,
            DistributorReturnSerializer,
        )
        from apps.commerce.services import create_distributor_return

        order = self._order(order_id)
        serializer = DistributorReturnCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return_request = run_service(
            create_distributor_return,
            order=order,
            user=request.user,
            items=serializer.validated_data["items"],
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(
            DistributorReturnSerializer(return_request).data,
            status=status.HTTP_201_CREATED,
        )


class MenuPriceProposalViewSet(CafeAccessMixin, viewsets.ReadOnlyModelViewSet):
    """Menu price review proposals; manager only, review never changes prices."""

    serializer_class = MenuPriceProposalSerializer
    read_roles = frozenset({CafeEmployee.Role.MANAGER})
    write_roles = read_roles

    def get_queryset(self):
        queryset = MenuPriceProposal.objects.filter(
            cafe=self.membership.cafe
        ).select_related(
            "cafe_product", "addon", "ingredient", "purchase_receipt", "reviewed_by"
        )
        status_value = self.request.query_params.get("status")
        if status_value:
            if status_value not in MenuPriceProposal.Status.values:
                raise ValidationError(
                    {"status": "وضعیت پیشنهاد معتبر نیست."}
                )
            queryset = queryset.filter(status=status_value)
        return queryset

    @action(detail=True, methods=["post"], url_path="review", url_name="review")
    def review(self, request, *args, **kwargs):
        proposal = self.get_object()
        serializer = MenuPriceProposalReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = run_service(
            review_menu_price_proposal,
            proposal=proposal,
            user=request.user,
            new_status=serializer.validated_data["action"],
            note=serializer.validated_data.get("note", ""),
        )
        return Response(MenuPriceProposalSerializer(updated).data)


class CafeCustomerLookupViewSet(CafeAccessMixin, viewsets.ViewSet):
    """Exact phone-number lookup of platform customer profiles for POS staff.

    Only a complete mobile number is accepted so the endpoint cannot be used
    to enumerate customers by phone fragments, name or username, and the
    response exposes only the display name and the phone number.
    """

    read_roles = frozenset(
        {
            CafeEmployee.Role.MANAGER,
            CafeEmployee.Role.CASHIER,
            CafeEmployee.Role.ACCOUNTANT,
        }
    )

    def list(self, request, *args, **kwargs):
        from apps.accounts.models import Customer
        from apps.accounts.serializers import normalize_iran_mobile

        query = (request.query_params.get("q") or "").strip()
        try:
            phone = normalize_iran_mobile(query)
        except ValidationError:
            return Response([])
        customers = (
            Customer.objects.filter(user__phone=phone)
            .select_related("user")
            .order_by("id")[:1]
        )
        rows = []
        for customer in customers:
            full_name = " ".join(
                part
                for part in [customer.user.first_name, customer.user.last_name]
                if part
            ).strip()
            rows.append(
                {
                    "id": customer.pk,
                    "full_name": full_name or customer.user.phone,
                    "phone": customer.user.phone,
                }
            )
        return Response(rows)


class CafePaymentMethodViewSet(CafeAccessMixin, viewsets.ViewSet):
    read_roles = frozenset(
        {
            CafeEmployee.Role.MANAGER,
            CafeEmployee.Role.CASHIER,
            CafeEmployee.Role.ACCOUNTANT,
        }
    )
    write_roles = frozenset({CafeEmployee.Role.MANAGER})

    def list(self, request, *args, **kwargs):
        methods = run_service(
            ensure_cafe_payment_methods, cafe=self.membership.cafe
        )
        return Response(CafePaymentMethodSerializer(methods, many=True).data)

    def update(self, request, *args, **kwargs):
        serializer = CafePaymentMethodsUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        methods = run_service(
            set_cafe_payment_methods,
            cafe=self.membership.cafe,
            enabled_codes=serializer.validated_data["enabled_codes"],
        )
        return Response(CafePaymentMethodSerializer(methods, many=True).data)


class CafeSettingsViewSet(CafeAccessMixin, viewsets.ViewSet):
    read_roles = frozenset(
        {
            CafeEmployee.Role.MANAGER,
            CafeEmployee.Role.CASHIER,
            CafeEmployee.Role.ACCOUNTANT,
        }
    )
    write_roles = frozenset({CafeEmployee.Role.MANAGER})

    def retrieve(self, request, *args, **kwargs):
        data = run_service(
            build_cafe_settings_payload, cafe=self.membership.cafe
        )
        return Response(data)

    def partial_update(self, request, *args, **kwargs):
        serializer = CafeSettingsSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = run_service(
            update_cafe_settings,
            cafe=self.membership.cafe,
            data=serializer.validated_data,
        )
        return Response(data)


class CafeOperationalPoliciesViewSet(CafeAccessMixin, viewsets.ViewSet):
    read_roles = frozenset(
        {
            CafeEmployee.Role.MANAGER,
            CafeEmployee.Role.CASHIER,
            CafeEmployee.Role.ACCOUNTANT,
        }
    )
    write_roles = frozenset({CafeEmployee.Role.MANAGER})

    def retrieve(self, request, *args, **kwargs):
        settings_obj = run_service(
            get_cafe_operational_settings, cafe=self.membership.cafe
        )
        return Response(CafeOperationalSettingsSerializer(settings_obj).data)

    def partial_update(self, request, *args, **kwargs):
        settings_obj = run_service(
            get_cafe_operational_settings, cafe=self.membership.cafe
        )
        serializer = CafeOperationalSettingsSerializer(
            instance=settings_obj, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        updated = run_service(
            update_cafe_operational_settings,
            cafe=self.membership.cafe,
            data=serializer.validated_data,
        )
        return Response(CafeOperationalSettingsSerializer(updated).data)
