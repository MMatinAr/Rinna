from django.urls import path
from .views import CafeProcurementViewSet

urlpatterns = [
    path("<str:cafe_slug>/procurement/catalog/", CafeProcurementViewSet.as_view({"get": "list"}), name="cafe-procurement-catalog"),
    path("<str:cafe_slug>/procurement/orders/", CafeProcurementViewSet.as_view({"get": "my_orders", "post": "create"}), name="cafe-procurement-order-list"),
    path("<str:cafe_slug>/procurement/orders/<int:pk>/cancel/", CafeProcurementViewSet.as_view({"post": "cancel"}), name="cafe-procurement-order-cancel"),
    path("<str:cafe_slug>/procurement/orders/<int:pk>/receive/", CafeProcurementViewSet.as_view({"post": "receive"}), name="cafe-procurement-order-receive"),
    path("<str:cafe_slug>/procurement/invoices/", CafeProcurementViewSet.as_view({"get": "invoices"}), name="cafe-procurement-invoice-list"),
]
