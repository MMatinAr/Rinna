from django.contrib import admin
from .models import CatalogItem, Distributor, DistributorEmployee, DistributorInventoryMovement, DistributorInvoice, DistributorOrder, DistributorOrderEvent, DistributorOrderItem, DistributorPayment, DistributorPriceHistory, DistributorProduct

admin.site.register(CatalogItem)
admin.site.register(Distributor)
admin.site.register(DistributorEmployee)
admin.site.register(DistributorProduct)
admin.site.register(DistributorPriceHistory)
admin.site.register(DistributorOrder)
admin.site.register(DistributorOrderItem)
admin.site.register(DistributorOrderEvent)
admin.site.register(DistributorInventoryMovement)
admin.site.register(DistributorInvoice)
admin.site.register(DistributorPayment)
