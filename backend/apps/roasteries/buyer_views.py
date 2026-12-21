from django.db.models import Prefetch
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .api_errors import run_service
from .models import (
    Roastery,
    RoasteryCart,
    RoasteryCartItem,
    RoasteryProduct,
    RoasteryProductVariant,
    RoasteryPurchaseOrder,
    RoasteryWishlistItem,
)
from .serializers import (
    CartItemCreateSerializer,
    CartItemUpdateSerializer,
    RoasteryCartItemSerializer,
    RoasteryCartSerializer,
    RoasteryOrderCreateSerializer,
    RoasteryPurchaseOrderSerializer,
    RoasteryWishlistItemSerializer,
    WishlistItemCreateSerializer,
)
from .services import (
    add_to_cart,
    cancel_buyer_order,
    get_customer_profile,
    place_order,
    set_cart_item_quantity,
)


class CustomerCartViewSet(viewsets.ModelViewSet):
    """The buyer's active carts; the roastery workspace has no access to them."""

    serializer_class = RoasteryCartSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            RoasteryCart.objects.filter(
                customer__user=self.request.user, status=RoasteryCart.Status.ACTIVE
            )
            .select_related("roastery")
            .prefetch_related("items__roastery_product_variant__roastery_product")
            .order_by("-created_at")
        )

    @action(detail=False, methods=["post"], url_path="items")
    def add_item(self, request):
        serializer = CartItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = run_service(add_to_cart, user=request.user, **serializer.validated_data)
        return Response(RoasteryCartSerializer(cart).data, status=status.HTTP_201_CREATED)


class CustomerCartItemViewSet(viewsets.ModelViewSet):
    serializer_class = RoasteryCartItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return RoasteryCartItem.objects.filter(
            cart__customer__user=self.request.user,
            cart__status=RoasteryCart.Status.ACTIVE,
        ).select_related("cart__roastery", "roastery_product_variant")

    def partial_update(self, request, *args, **kwargs):
        item = self.get_object()
        serializer = CartItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run_service(set_cart_item_quantity, item=item, **serializer.validated_data)
        return Response(RoasteryCartSerializer(item.cart).data)

    def destroy(self, request, *args, **kwargs):
        item = self.get_object()
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomerWishlistViewSet(viewsets.ModelViewSet):
    """Products the signed-in buyer saved; private to that buyer's account."""

    serializer_class = RoasteryWishlistItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            RoasteryWishlistItem.objects.filter(
                customer__user=self.request.user,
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
        customer = get_customer_profile(request.user)
        item, created = RoasteryWishlistItem.objects.get_or_create(
            customer=customer, roastery_product=product
        )
        return Response(
            RoasteryWishlistItemSerializer(self._reload(item)).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def destroy_by_product(self, request, product_id=None):
        RoasteryWishlistItem.objects.filter(
            customer__user=request.user, roastery_product_id=product_id
        ).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _reload(self, item):
        return self.get_queryset().get(pk=item.pk)


class CustomerOrderViewSet(viewsets.ModelViewSet):
    serializer_class = RoasteryPurchaseOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            RoasteryPurchaseOrder.objects.filter(customer__user=self.request.user)
            .select_related("roastery")
            .prefetch_related("items")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return RoasteryOrderCreateSerializer
        return RoasteryPurchaseOrderSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = run_service(place_order, user=request.user, **serializer.validated_data)
        return Response(
            RoasteryPurchaseOrderSerializer(order).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = run_service(
            cancel_buyer_order, order=self.get_object(), user=request.user
        )
        return Response(RoasteryPurchaseOrderSerializer(order).data)
