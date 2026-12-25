import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.commerce.models import Distributor, DistributorEmployee
from apps.marketplace.models import Business, Category

from .models import (
    Invitation,
    Manufacturer,
    ManufacturerCatalogProduct,
    ManufacturerDistributor,
    ManufacturerMembership,
    ManufacturerPriceList,
    ManufacturerPriceListItem,
)
from .serializers import (
    InvitationCreateSerializer,
    InvitationSerializer,
    ManufacturerCatalogProductSerializer,
    ManufacturerDistributorSerializer,
    ManufacturerPriceListSerializer,
    ManufacturerRegionSerializer,
    PublishPriceListSerializer,
    distributor_status,
)


def resolve_manufacturer_context(user):
    """Return (manufacturer, is_owner) for the signed-in user, or (None, False)."""
    membership = (
        ManufacturerMembership.objects.select_related("manufacturer")
        .filter(user=user, is_active=True, manufacturer__is_active=True)
        .order_by("id")
        .first()
    )
    if membership is not None:
        is_owner = (
            membership.role == ManufacturerMembership.Role.OWNER
            or membership.manufacturer.owner_id == user.id
        )
        return membership.manufacturer, is_owner
    owned = Manufacturer.objects.filter(owner=user, is_active=True).order_by("id").first()
    if owned is not None:
        return owned, True
    return None, False


class ManufacturerAccessMixin:
    manufacturer = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        manufacturer, is_owner = resolve_manufacturer_context(request.user)
        if manufacturer is None:
            raise PermissionDenied("حساب شما به هیچ تولیدکننده‌ای متصل نیست.")
        self.manufacturer = manufacturer
        self.is_owner = is_owner

    def require_owner(self):
        if not self.is_owner:
            raise PermissionDenied("فقط مالک تولیدکننده اجازهٔ انجام این عملیات را دارد.")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["manufacturer"] = self.manufacturer
        return context


class ManufacturerDashboardView(ManufacturerAccessMixin, generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
        links = list(
            ManufacturerDistributor.objects.select_related("distributor").filter(
                manufacturer=self.manufacturer
            )
        )
        approved_distributors = sum(1 for link in links if link.is_active)
        active_distributors = sum(
            1 for link in links if distributor_status(link) == "active"
        )
        active_distributor_ids = [
            link.distributor_id
            for link in links
            if distributor_status(link) == "active"
        ]
        products = self.manufacturer.catalog_products.all()
        regions = list(self.manufacturer.regions.all())
        covered_regions = sum(
            1
            for region in regions
            if region.distributors.filter(id__in=active_distributor_ids).exists()
        )
        return Response(
            {
                "manufacturer": {
                    "id": self.manufacturer.id,
                    "name": self.manufacturer.name,
                    "city": self.manufacturer.city,
                    "province": self.manufacturer.province,
                },
                "is_owner": self.is_owner,
                "active_distributors": active_distributors,
                "approved_distributors": approved_distributors,
                "orders_today": 0,
                "active_products": products.filter(
                    status=ManufacturerCatalogProduct.Status.ACTIVE
                ).count(),
                "products_needing_review": products.filter(
                    status=ManufacturerCatalogProduct.Status.NEEDS_REVIEW
                ).count(),
                "covered_regions": covered_regions,
                "uncovered_regions": len(regions) - covered_regions,
                "on_time_delivery_rate": 0.0,
                "on_time_delivery_change": 0.0,
            }
        )


class ManufacturerCatalogProductViewSet(ManufacturerAccessMixin, viewsets.GenericViewSet):
    def _queryset(self):
        return self.manufacturer.catalog_products.select_related("category")

    def list(self, request, *args, **kwargs):
        queryset = self._queryset()
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(barcode__icontains=search)
                | Q(packaging__icontains=search)
            )
        status_value = (request.query_params.get("status") or "").strip()
        if status_value:
            queryset = queryset.filter(status=status_value)
        page = self.paginate_queryset(queryset)
        serializer = ManufacturerCatalogProductSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)

    def create(self, request, *args, **kwargs):
        self.require_owner()
        serializer = ManufacturerCatalogProductSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            raise ValidationError(
                {"barcode": "این بارکد قبلاً در کاتالوگ این تولیدکننده ثبت شده است."}
            )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        product = get_object_or_404(self._queryset(), pk=kwargs.get("pk"))
        serializer = ManufacturerCatalogProductSerializer(
            product, context=self.get_serializer_context()
        )
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        self.require_owner()
        product = get_object_or_404(self._queryset(), pk=kwargs.get("pk"))
        serializer = ManufacturerCatalogProductSerializer(
            product,
            data=request.data,
            partial=True,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            raise ValidationError(
                {"barcode": "این بارکد قبلاً در کاتالوگ این تولیدکننده ثبت شده است."}
            )
        return Response(serializer.data)


class ManufacturerCategoryListView(ManufacturerAccessMixin, generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
        rows = Category.objects.order_by("name").values("id", "name")
        return Response(list(rows))


class ManufacturerPriceListViewSet(ManufacturerAccessMixin, viewsets.GenericViewSet):
    def list(self, request, *args, **kwargs):
        queryset = self.manufacturer.price_lists.prefetch_related("items")
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(status__icontains=search) | Q(effective_from__icontains=search)
            )
        status_value = (request.query_params.get("status") or "").strip()
        if status_value:
            queryset = queryset.filter(status=status_value)
        page = self.paginate_queryset(queryset)
        serializer = ManufacturerPriceListSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)


class ManufacturerPricePublishView(ManufacturerAccessMixin, generics.GenericAPIView):
    def post(self, request, *args, **kwargs):
        self.require_owner()
        serializer = PublishPriceListSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        product_ids = list(dict.fromkeys(data.get("product_ids") or []))
        products = self.manufacturer.catalog_products.all()
        if product_ids:
            selected = list(products.filter(id__in=product_ids))
            if len(selected) != len(product_ids):
                raise ValidationError(
                    {"product_ids": "برخی از محصولات انتخاب‌شده در کاتالوگ این تولیدکننده نیستند."}
                )
        else:
            selected = list(
                products.filter(status=ManufacturerCatalogProduct.Status.ACTIVE)
            )
        if not selected:
            raise ValidationError({"product_ids": "محصولی برای انتشار در لیست قیمت انتخاب نشده است."})

        today = timezone.localdate()
        new_status = (
            ManufacturerPriceList.Status.ACTIVE
            if data["effective_from"] <= today
            else ManufacturerPriceList.Status.SCHEDULED
        )
        with transaction.atomic():
            current_max = (
                ManufacturerPriceList.objects.filter(manufacturer=self.manufacturer)
                .aggregate(Max("version"))["version__max"]
                or 0
            )
            if new_status == ManufacturerPriceList.Status.ACTIVE:
                ManufacturerPriceList.objects.filter(
                    manufacturer=self.manufacturer,
                    status=ManufacturerPriceList.Status.ACTIVE,
                ).update(status=ManufacturerPriceList.Status.ARCHIVED)
            price_list = ManufacturerPriceList.objects.create(
                manufacturer=self.manufacturer,
                version=current_max + 1,
                status=new_status,
                effective_from=data["effective_from"],
                effective_until=data.get("effective_until"),
                published_at=timezone.now(),
            )
            ManufacturerPriceListItem.objects.bulk_create(
                [
                    ManufacturerPriceListItem(
                        price_list=price_list,
                        product=product,
                        base_price=product.base_price,
                        currency=product.currency,
                    )
                    for product in selected
                ]
            )
        output = ManufacturerPriceListSerializer(
            ManufacturerPriceList.objects.prefetch_related("items").get(pk=price_list.pk)
        )
        return Response(output.data, status=status.HTTP_201_CREATED)


class ManufacturerDistributorViewSet(ManufacturerAccessMixin, viewsets.GenericViewSet):
    def list(self, request, *args, **kwargs):
        queryset = (
            ManufacturerDistributor.objects.select_related("distributor")
            .filter(manufacturer=self.manufacturer)
        )
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(distributor__name__icontains=search)
        status_value = (request.query_params.get("status") or "").strip()
        if status_value:
            matching_ids = [
                link.id for link in queryset if distributor_status(link) == status_value
            ]
            queryset = queryset.filter(id__in=matching_ids)
        page = self.paginate_queryset(queryset)
        serializer = ManufacturerDistributorSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)

    def create(self, request, *args, **kwargs):
        self.require_owner()
        try:
            distributor_id = int(request.data.get("distributor_id"))
        except (TypeError, ValueError):
            raise ValidationError(
                {"distributor_id": "شناسه پخش‌کننده باید عددی باشد."}
            )
        distributor = Distributor.objects.filter(pk=distributor_id).first()
        if distributor is None:
            raise ValidationError({"distributor_id": "پخش‌کننده پیدا نشد."})
        if distributor.status != Distributor.Status.ACTIVE:
            raise ValidationError(
                {"distributor_id": "فقط پخش‌کننده فعال را می‌توان به شبکه افزود."}
            )
        duplicate_error = ValidationError(
            {"distributor_id": "این پخش‌کننده قبلاً در شبکه این تولیدکننده است."}
        )
        if ManufacturerDistributor.objects.filter(
            manufacturer=self.manufacturer, distributor=distributor
        ).exists():
            raise duplicate_error
        try:
            with transaction.atomic():
                link = ManufacturerDistributor.objects.create(
                    manufacturer=self.manufacturer, distributor=distributor
                )
        except IntegrityError:
            raise duplicate_error
        serializer = ManufacturerDistributorSerializer(
            link, context=self.get_serializer_context()
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        self.require_owner()
        link = get_object_or_404(
            ManufacturerDistributor,
            pk=kwargs.get("pk"),
            manufacturer=self.manufacturer,
        )
        link.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ManufacturerRegionViewSet(ManufacturerAccessMixin, viewsets.GenericViewSet):
    def list(self, request, *args, **kwargs):
        queryset = self.manufacturer.regions.prefetch_related("distributors")
        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(city__icontains=search)
                | Q(province__icontains=search)
            )
        page = self.paginate_queryset(queryset)
        serializer = ManufacturerRegionSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_invitation_url(token: str) -> str:
    return f"{settings.FRONTEND_BASE_URL.rstrip('/')}/invite/{token}"


class InvitationCreateView(ManufacturerAccessMixin, generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
        queryset = self.manufacturer.invitations.all()
        target_type = (request.query_params.get("target_type") or "").strip()
        if target_type:
            queryset = queryset.filter(target_type=target_type)
        target_id = (request.query_params.get("target_id") or "").strip()
        if target_id:
            queryset = queryset.filter(target_id=target_id)
        page = self.paginate_queryset(queryset)
        serializer = InvitationSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def post(self, request, *args, **kwargs):
        self.require_owner()
        serializer = InvitationCreateSerializer(
            data=request.data, context={"manufacturer": self.manufacturer}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        token = secrets.token_urlsafe(32)
        invitation = Invitation.objects.create(
            manufacturer=self.manufacturer,
            target_type=data["target_type"],
            target_id=data["target_id"],
            target_name=data.get("target_name", ""),
            role=data.get("role", ""),
            max_uses=data.get("max_uses", 1),
            token_hash=hash_invitation_token(token),
            expires_at=timezone.now() + timedelta(hours=24),
            created_by=request.user,
        )
        payload = dict(InvitationSerializer(invitation).data)
        payload["token"] = token
        payload["url"] = build_invitation_url(token)
        return Response(payload, status=status.HTTP_201_CREATED)


class InvitationRevokeView(ManufacturerAccessMixin, generics.GenericAPIView):
    def delete(self, request, pk, *args, **kwargs):
        self.require_owner()
        invitation = get_object_or_404(
            Invitation, pk=pk, manufacturer=self.manufacturer
        )
        if invitation.revoked_at is None and invitation.used_at is None:
            invitation.revoked_at = timezone.now()
            invitation.save(update_fields=["revoked_at"])
        return Response(InvitationSerializer(invitation).data)


class InvitationTokenLookupView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token, *args, **kwargs):
        invitation = Invitation.objects.filter(
            token_hash=hash_invitation_token(token)
        ).first()
        if invitation is None:
            raise NotFound("دعوت‌نامه پیدا نشد.")
        return Response(
            {
                "status": invitation.status,
                "target_type": invitation.target_type,
                "target_name": invitation.target_name,
                "role": invitation.role,
                "expires_at": invitation.expires_at,
            }
        )


class InvitationAcceptView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, token, *args, **kwargs):
        token_hash = hash_invitation_token(token)
        with transaction.atomic():
            invitation = (
                Invitation.objects.select_for_update()
                .select_related("manufacturer")
                .filter(token_hash=token_hash)
                .first()
            )
            if invitation is None:
                raise NotFound("دعوت‌نامه پیدا نشد.")
            if invitation.revoked_at is not None:
                raise ValidationError({"detail": "این دعوت‌نامه لغو شده است."})
            if invitation.used_at is not None or invitation.use_count >= invitation.max_uses:
                raise ValidationError({"detail": "این دعوت‌نامه قبلاً استفاده شده است."})
            if invitation.expires_at <= timezone.now():
                raise ValidationError({"detail": "مدت اعتبار این دعوت‌نامه به پایان رسیده است."})
            if not invitation.manufacturer.is_active:
                raise ValidationError(
                    {"detail": "فعالیت این تولیدکننده متوقف شده است."}
                )

            if invitation.target_type == Invitation.TargetType.DISTRIBUTOR:
                link = (
                    ManufacturerDistributor.objects.filter(
                        manufacturer=invitation.manufacturer,
                        distributor_id=invitation.target_id,
                        is_active=True,
                    )
                    .first()
                )
                if link is None:
                    raise ValidationError(
                        {"detail": "پخش‌کنندهٔ هدف دیگر در شبکهٔ این تولیدکننده فعال نیست."}
                    )
                distributor = Distributor.objects.get(pk=link.distributor_id)
                if distributor.status in {
                    Distributor.Status.SUSPENDED,
                    Distributor.Status.REJECTED,
                }:
                    raise ValidationError(
                        {"detail": "پخش‌کنندهٔ هدف تعلیق یا رد شده است و نمی‌تواند دعوت را بپذیرد."}
                    )
                role_value = invitation.role or DistributorEmployee.Role.SALES
                allowed_roles = {choice for choice, _label in DistributorEmployee.Role.choices}
                if role_value not in allowed_roles:
                    role_value = DistributorEmployee.Role.SALES
                DistributorEmployee.objects.update_or_create(
                    distributor=distributor,
                    user=request.user,
                    defaults={"role": role_value, "is_active": True},
                )
            else:
                business = (
                    Business.objects.filter(pk=int(invitation.target_id)).first()
                    if str(invitation.target_id).isdigit()
                    else None
                )
                if business is None:
                    raise ValidationError(
                        {"detail": "کسب‌وکار هدف این دعوت‌نامه پیدا نشد."}
                    )
                if business.owner_id != request.user.id:
                    raise ValidationError(
                        {
                            "detail": "این دعوت‌نامه برای کسب‌وکار حساب دیگری صادر شده است؛ با حساب مدیر آن کسب‌وکار وارد شوید."
                        }
                    )
            invitation.use_count += 1
            invitation.used_at = timezone.now()
            invitation.save(update_fields=["use_count", "used_at"])

        return Response(
            {
                "detail": "دعوت‌نامه پذیرفته شد.",
                "target_type": invitation.target_type,
                "target_id": invitation.target_id,
                "target_name": invitation.target_name,
            }
        )
