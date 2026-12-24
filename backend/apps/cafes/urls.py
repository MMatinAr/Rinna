from django.urls import path

from .views import (
    AcceptCafeEmployeeInviteView,
    AddonRecipeItemViewSet,
    AddonViewSet,
    CafeDashboardViewSet,
    CafeCustomerLookupViewSet,
    CafeEmployeeActivityViewSet,
    CafeEmployeeViewSet,
    CafeOperationalPoliciesViewSet,
    CafePaymentMethodViewSet,
    CafeSettingsViewSet,
    CafeInvoiceViewSet,
    CafeOrderViewSet,
    CafeProductAddonViewSet,
    CafeProductCompanionGroupViewSet,
    CafeProductViewSet,
    RecipeImportView,
    RecipeImportJobViewSet,
    RecipeImportRowViewSet,
    RecipeLibraryView,
    CompanionGroupOptionViewSet,
    CompanionGroupViewSet,
    CafeReportViewSet,
    CafeRoasteryCartItemViewSet,
    CafeRoasteryCartViewSet,
    CafeRoasteryOrderViewSet,
    CafeRoasteryWishlistViewSet,
    CafeSupplyOrderViewSet,
    CafeWorkspaceListView,
    CafeDistributorReturnViewSet,
    CafeShiftViewSet,
    CafeTableViewSet,
    CafeViewSet,
    CafeDigitalMenuSettingsViewSet,
    CafeDigitalMenuPreviewViewSet,
    ExpenseCategoryViewSet,
    ExpenseViewSet,
    IngredientViewSet,
    MenuPriceProposalViewSet,
    InventoryTransactionViewSet,
    PurchaseReceiptViewSet,
    SupplierViewSet,
    PublicCafeOrderViewSet,
    ProductCategoryViewSet,
    ProductRecipeItemViewSet,
    PublicCafeMenuViewSet,
    PublicCafeMenuContractViewSet,
    CafeDigitalMenuPublicationViewSet,
    PublicCafePartnershipRequestViewSet,
    PublicCafeTableMenuView,
    TableCartItemViewSet,
    TableCartViewSet,
    TableOrderViewSet,
)

urlpatterns = [
    path(
        "qr/<uuid:qr_token>/",
        PublicCafeTableMenuView.as_view({"get": "retrieve"}),
        name="cafe-table-qr-menu",
    ),
    path(
        "qr/<uuid:qr_token>/cart/",
        TableCartViewSet.as_view({"post": "create"}),
        name="cafe-table-cart",
    ),
    path(
        "qr/<uuid:qr_token>/cart/<uuid:session_token>/",
        TableCartViewSet.as_view({"get": "retrieve"}),
        name="cafe-table-cart-detail",
    ),
    path(
        "qr/<uuid:qr_token>/cart/items/",
        TableCartItemViewSet.as_view({"post": "create"}),
        name="cafe-table-cart-item-list",
    ),
    path(
        "qr/<uuid:qr_token>/cart/items/<int:pk>/",
        TableCartItemViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="cafe-table-cart-item-detail",
    ),
    path(
        "qr/<uuid:qr_token>/orders/",
        TableOrderViewSet.as_view({"post": "create"}),
        name="cafe-table-order-list",
    ),
    path(
        "qr/<uuid:qr_token>/orders/<str:order_number>/",
        TableOrderViewSet.as_view({"get": "retrieve"}),
        name="cafe-table-order-detail",
    ),
    path(
        "partnership-requests/",
        PublicCafePartnershipRequestViewSet.as_view({"post": "create"}),
        name="cafe-partnership-request-create",
    ),
    path(
        "partnership-requests/me/",
        PublicCafePartnershipRequestViewSet.as_view({"get": "me"}),
        name="cafe-partnership-request-me",
    ),
    path(
        "workspaces/",
        CafeWorkspaceListView.as_view(),
        name="cafe-workspaces",
    ),
    path(
        "<str:cafe_slug>/me/",
        CafeViewSet.as_view({"get": "me", "patch": "me"}),
        name="cafe-me",
    ),
    path(
        "<str:cafe_slug>/employees/",
        CafeEmployeeViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-employee-list",
    ),
    path(
        "<str:cafe_slug>/employees/activity/",
        CafeEmployeeActivityViewSet.as_view({"get": "list"}),
        name="cafe-employee-activity",
    ),
    path(
        "<str:cafe_slug>/employees/<int:pk>/",
        CafeEmployeeViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-employee-detail",
    ),
    path(
        "<str:cafe_slug>/employees/<int:pk>/resend-invite/",
        CafeEmployeeViewSet.as_view({"post": "resend_invite"}),
        name="cafe-employee-resend-invite",
    ),
    path(
        "<str:cafe_slug>/employees/<int:pk>/revoke-sessions/",
        CafeEmployeeViewSet.as_view({"post": "revoke_sessions"}),
        name="cafe-employee-revoke-sessions",
    ),
    path(
        "<str:cafe_slug>/tables/",
        CafeTableViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-table-list",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/",
        CafeTableViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-table-detail",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/qr/",
        CafeTableViewSet.as_view({"get": "qr"}),
        name="cafe-table-qr",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/qr-rotate/",
        CafeTableViewSet.as_view({"post": "qr_rotate"}),
        name="cafe-table-qr-rotate",
    ),
    path(
        "<str:cafe_slug>/tables/<int:pk>/open-invoices/",
        CafeTableViewSet.as_view({"get": "open_invoices"}),
        name="cafe-table-open-invoices",
    ),
    path(
        "<str:cafe_slug>/customers/",
        CafeCustomerLookupViewSet.as_view({"get": "list"}),
        name="cafe-customer-list",
    ),
    path(
        "<str:cafe_slug>/payment-methods/",
        CafePaymentMethodViewSet.as_view({"get": "list", "patch": "update"}),
        name="cafe-payment-method-list",
    ),
    path(
        "<str:cafe_slug>/settings/",
        CafeSettingsViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="cafe-settings",
    ),
    path(
        "<str:cafe_slug>/operational-policies/",
        CafeOperationalPoliciesViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="cafe-operational-policies",
    ),
    path(
        "<str:cafe_slug>/digital-menu/settings/",
        CafeDigitalMenuSettingsViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="cafe-digital-menu-settings",
    ),
    path(
        "<str:cafe_slug>/digital-menu/qr/",
        CafeDigitalMenuSettingsViewSet.as_view({"get": "qr"}),
        name="cafe-digital-menu-qr",
    ),
    path(
        "<str:cafe_slug>/digital-menu/preview/",
        CafeDigitalMenuPreviewViewSet.as_view({"get": "retrieve"}),
        name="cafe-digital-menu-preview",
    ),
    path(
        "<str:cafe_slug>/digital-menu/publication/",
        CafeDigitalMenuPublicationViewSet.as_view({"post": "create"}),
        name="cafe-digital-menu-publication",
    ),
    path(
        "<str:cafe_slug>/digital-menu/unpublish/",
        CafeDigitalMenuPublicationViewSet.as_view({"post": "unpublish"}),
        name="cafe-digital-menu-unpublish",
    ),
    path(
        "<str:cafe_slug>/digital-menu/stats/",
        CafeDigitalMenuPublicationViewSet.as_view({"get": "stats"}),
        name="cafe-digital-menu-stats",
    ),
    path(
        "<str:cafe_slug>/public-orders/",
        PublicCafeOrderViewSet.as_view({"post": "create"}),
        name="cafe-public-order-create",
    ),
    path(
        "<str:cafe_slug>/invoices/",
        CafeInvoiceViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-invoice-list",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/",
        CafeInvoiceViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="cafe-invoice-detail",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/items/",
        CafeInvoiceViewSet.as_view({"post": "add_item"}),
        name="cafe-invoice-item-list",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/items/<int:item_pk>/",
        CafeInvoiceViewSet.as_view(
            {"patch": "item_detail", "delete": "item_detail"}
        ),
        name="cafe-invoice-item-detail",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/payments/",
        CafeInvoiceViewSet.as_view({"post": "payment"}),
        name="cafe-invoice-payment",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/checkout/",
        CafeInvoiceViewSet.as_view({"post": "checkout"}),
        name="cafe-invoice-checkout",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/void/",
        CafeInvoiceViewSet.as_view({"post": "void"}),
        name="cafe-invoice-void",
    ),
    path(
        "<str:cafe_slug>/invoices/<int:pk>/refunds/",
        CafeInvoiceViewSet.as_view({"post": "refund"}),
        name="cafe-invoice-refund",
    ),
    path(
        "<str:cafe_slug>/shifts/",
        CafeShiftViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-shift-list",
    ),
    path(
        "<str:cafe_slug>/shifts/current/",
        CafeShiftViewSet.as_view({"get": "current"}),
        name="cafe-shift-current",
    ),
    path(
        "<str:cafe_slug>/shifts/<int:pk>/",
        CafeShiftViewSet.as_view({"get": "retrieve"}),
        name="cafe-shift-detail",
    ),
    path(
        "<str:cafe_slug>/shifts/<int:pk>/close/",
        CafeShiftViewSet.as_view({"post": "close"}),
        name="cafe-shift-close",
    ),
    path(
        "<str:cafe_slug>/shifts/<int:pk>/finalize/",
        CafeShiftViewSet.as_view({"post": "finalize"}),
        name="cafe-shift-finalize",
    ),
    path(
        "<str:cafe_slug>/expense-categories/",
        ExpenseCategoryViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-expense-category-list",
    ),
    path(
        "<str:cafe_slug>/expense-categories/<int:pk>/",
        ExpenseCategoryViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-expense-category-detail",
    ),
    path(
        "<str:cafe_slug>/expenses/",
        ExpenseViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-expense-list",
    ),
    path(
        "<str:cafe_slug>/expenses/<int:pk>/",
        ExpenseViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update"}
        ),
        name="cafe-expense-detail",
    ),
    path(
        "<str:cafe_slug>/expenses/<int:pk>/void/",
        ExpenseViewSet.as_view({"post": "void"}),
        name="cafe-expense-void",
    ),
    path(
        "<str:cafe_slug>/dashboard/",
        CafeDashboardViewSet.as_view({"get": "list"}),
        name="cafe-dashboard",
    ),
    path(
        "<str:cafe_slug>/reports/sales/",
        CafeReportViewSet.as_view({"get": "sales"}),
        name="cafe-report-sales",
    ),
    path(
        "<str:cafe_slug>/reports/products/",
        CafeReportViewSet.as_view({"get": "products"}),
        name="cafe-report-products",
    ),
    path(
        "<str:cafe_slug>/reports/profitability/",
        CafeReportViewSet.as_view({"get": "profitability"}),
        name="cafe-report-profitability",
    ),
    path(
        "<str:cafe_slug>/reports/inventory/",
        CafeReportViewSet.as_view({"get": "inventory"}),
        name="cafe-report-inventory",
    ),
    path(
        "<str:cafe_slug>/reports/shifts/",
        CafeReportViewSet.as_view({"get": "shifts"}),
        name="cafe-report-shifts",
    ),
    path(
        "<str:cafe_slug>/reports/payments/",
        CafeReportViewSet.as_view({"get": "payments"}),
        name="cafe-report-payments",
    ),
    path(
        "<str:cafe_slug>/reports/expenses/",
        CafeReportViewSet.as_view({"get": "expenses"}),
        name="cafe-report-expenses",
    ),
    path(
        "<str:cafe_slug>/orders/",
        CafeOrderViewSet.as_view({"get": "list"}),
        name="cafe-order-list",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/",
        CafeOrderViewSet.as_view({"get": "retrieve"}),
        name="cafe-order-detail",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/status/",
        CafeOrderViewSet.as_view({"post": "change_status"}),
        name="cafe-order-status",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/accept/",
        CafeOrderViewSet.as_view({"post": "accept"}),
        name="cafe-order-accept",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/reject/",
        CafeOrderViewSet.as_view({"post": "reject"}),
        name="cafe-order-reject",
    ),
    path(
        "<str:cafe_slug>/orders/<int:pk>/payment/",
        CafeOrderViewSet.as_view({"post": "payment"}),
        name="cafe-order-payment",
    ),
    path(
        "<str:cafe_slug>/roastery-cart/",
        CafeRoasteryCartViewSet.as_view({"get": "list"}),
        name="cafe-roastery-cart-list",
    ),
    path(
        "<str:cafe_slug>/roastery-cart/items/",
        CafeRoasteryCartViewSet.as_view({"post": "add_item"}),
        name="cafe-roastery-cart-item-add",
    ),
    path(
        "<str:cafe_slug>/roastery-cart/items/<int:pk>/",
        CafeRoasteryCartItemViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="cafe-roastery-cart-item-detail",
    ),
    path(
        "<str:cafe_slug>/roastery-wishlist/",
        CafeRoasteryWishlistViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-roastery-wishlist-list",
    ),
    path(
        "<str:cafe_slug>/roastery-wishlist/<int:product_id>/",
        CafeRoasteryWishlistViewSet.as_view({"delete": "destroy_by_product"}),
        name="cafe-roastery-wishlist-product-detail",
    ),
    path(
        "<str:cafe_slug>/roastery-orders/",
        CafeRoasteryOrderViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-roastery-order-list",
    ),
    path(
        "<str:cafe_slug>/roastery-orders/<int:pk>/",
        CafeRoasteryOrderViewSet.as_view({"get": "retrieve"}),
        name="cafe-roastery-order-detail",
    ),
    path(
        "<str:cafe_slug>/roastery-orders/<int:pk>/cancel/",
        CafeRoasteryOrderViewSet.as_view({"post": "cancel"}),
        name="cafe-roastery-order-cancel",
    ),
    path(
        "<str:cafe_slug>/supply-orders/",
        CafeSupplyOrderViewSet.as_view({"get": "list"}),
        name="cafe-supply-order-list",
    ),
    path(
        "<str:cafe_slug>/supply-orders/<str:order_id>/",
        CafeSupplyOrderViewSet.as_view({"get": "retrieve"}),
        name="cafe-supply-order-detail",
    ),
    path(
        "<str:cafe_slug>/supply-orders/<str:order_id>/confirm-delivery/",
        CafeSupplyOrderViewSet.as_view({"post": "confirm_delivery"}),
        name="cafe-supply-order-confirm-delivery",
    ),
    path(
        "<str:cafe_slug>/supply-orders/<str:order_id>/cancel/",
        CafeSupplyOrderViewSet.as_view({"post": "cancel"}),
        name="cafe-supply-order-cancel",
    ),
    path(
        "<str:cafe_slug>/supply-orders/<str:order_id>/returns/",
        CafeDistributorReturnViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-supply-order-return-list",
    ),
    path(
        "<str:cafe_slug>/menu-price-proposals/",
        MenuPriceProposalViewSet.as_view({"get": "list"}),
        name="cafe-menu-price-proposal-list",
    ),
    path(
        "<str:cafe_slug>/menu-price-proposals/<int:pk>/",
        MenuPriceProposalViewSet.as_view({"get": "retrieve"}),
        name="cafe-menu-price-proposal-detail",
    ),
    path(
        "<str:cafe_slug>/menu-price-proposals/<int:pk>/review/",
        MenuPriceProposalViewSet.as_view({"post": "review"}),
        name="cafe-menu-price-proposal-review",
    ),
    path(
        "<str:cafe_slug>/menu/",
        PublicCafeMenuViewSet.as_view({"get": "retrieve"}),
        name="cafe-public-menu",
    ),
    path(
        "<str:cafe_slug>/menu/categories/",
        ProductCategoryViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-category-list",
    ),
    path(
        "<str:cafe_slug>/menu/categories/<int:pk>/",
        ProductCategoryViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-category-detail",
    ),
    path(
        "<str:cafe_slug>/menu/products/",
        CafeProductViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-product-list",
    ),
    path(
        "<str:cafe_slug>/menu/products/bulk/",
        CafeProductViewSet.as_view({"post": "bulk"}),
        name="cafe-product-bulk",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:pk>/",
        CafeProductViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-product-detail",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:pk>/cost-preview/",
        CafeProductViewSet.as_view({"get": "cost_preview"}),
        name="cafe-product-cost-preview",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/addons/",
        CafeProductAddonViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-product-addon-list",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/addons/<int:addon_pk>/",
        CafeProductAddonViewSet.as_view({"delete": "destroy"}),
        name="cafe-product-addon-detail",
    ),
    path(
        "<str:cafe_slug>/menu/companion-groups/",
        CompanionGroupViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-companion-group-list",
    ),
    path(
        "<str:cafe_slug>/menu/companion-groups/<int:pk>/",
        CompanionGroupViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-companion-group-detail",
    ),
    path(
        "<str:cafe_slug>/menu/companion-groups/<int:group_pk>/options/",
        CompanionGroupOptionViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-companion-group-option-list",
    ),
    path(
        "<str:cafe_slug>/menu/companion-groups/<int:group_pk>/options/<int:pk>/",
        CompanionGroupOptionViewSet.as_view({"delete": "destroy"}),
        name="cafe-companion-group-option-detail",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/companion-groups/",
        CafeProductCompanionGroupViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-product-companion-group-list",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/companion-groups/<int:pk>/",
        CafeProductCompanionGroupViewSet.as_view({"delete": "destroy"}),
        name="cafe-product-companion-group-detail",
    ),
    path(
        "<str:cafe_slug>/menu/addons/",
        AddonViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-addon-list",
    ),
    path(
        "<str:cafe_slug>/menu/addons/<int:pk>/",
        AddonViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-addon-detail",
    ),
    path(
        "<str:cafe_slug>/menu/addons/<int:pk>/cost-preview/",
        AddonViewSet.as_view({"get": "cost_preview"}),
        name="cafe-addon-cost-preview",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/import/",
        RecipeImportView.as_view(),
        name="cafe-recipe-import",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/library/",
        RecipeLibraryView.as_view(),
        name="cafe-recipe-library",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/imports/",
        RecipeImportJobViewSet.as_view({"post": "create"}),
        name="cafe-recipe-import-job-list",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/imports/<int:pk>/",
        RecipeImportJobViewSet.as_view({"get": "retrieve"}),
        name="cafe-recipe-import-job-detail",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/imports/<int:pk>/validate/",
        RecipeImportJobViewSet.as_view({"post": "validate"}),
        name="cafe-recipe-import-job-validate",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/imports/<int:pk>/commit/",
        RecipeImportJobViewSet.as_view({"post": "commit"}),
        name="cafe-recipe-import-job-commit",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/imports/<int:job_pk>/rows/",
        RecipeImportRowViewSet.as_view({"get": "list"}),
        name="cafe-recipe-import-row-list",
    ),
    path(
        "<str:cafe_slug>/menu/recipes/imports/<int:job_pk>/rows/<int:pk>/",
        RecipeImportRowViewSet.as_view({"patch": "partial_update"}),
        name="cafe-recipe-import-row-detail",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/recipe/",
        ProductRecipeItemViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-product-recipe-list",
    ),
    path(
        "<str:cafe_slug>/menu/products/<int:product_pk>/recipe/<int:pk>/",
        ProductRecipeItemViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="cafe-product-recipe-detail",
    ),
    path(
        "<str:cafe_slug>/menu/addons/<int:addon_pk>/recipe/",
        AddonRecipeItemViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-addon-recipe-list",
    ),
    path(
        "<str:cafe_slug>/menu/addons/<int:addon_pk>/recipe/<int:pk>/",
        AddonRecipeItemViewSet.as_view(
            {"patch": "partial_update", "delete": "destroy"}
        ),
        name="cafe-addon-recipe-detail",
    ),
    path(
        "<str:cafe_slug>/inventory/ingredients/",
        IngredientViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-ingredient-list",
    ),
    path(
        "<str:cafe_slug>/inventory/ingredients/<int:pk>/",
        IngredientViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-ingredient-detail",
    ),
    path(
        "<str:cafe_slug>/inventory/transactions/",
        InventoryTransactionViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-inventory-transaction-list",
    ),
    path(
        "<str:cafe_slug>/inventory/transactions/<int:pk>/",
        InventoryTransactionViewSet.as_view({"get": "retrieve"}),
        name="cafe-inventory-transaction-detail",
    ),
    path(
        "<str:cafe_slug>/suppliers/",
        SupplierViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-supplier-list",
    ),
    path(
        "<str:cafe_slug>/suppliers/<int:pk>/",
        SupplierViewSet.as_view(
            {
                "get": "retrieve",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="cafe-supplier-detail",
    ),
    path(
        "<str:cafe_slug>/purchase-receipts/",
        PurchaseReceiptViewSet.as_view({"get": "list", "post": "create"}),
        name="cafe-purchase-receipt-list",
    ),
    path(
        "<str:cafe_slug>/purchase-receipts/<int:pk>/",
        PurchaseReceiptViewSet.as_view({"get": "retrieve"}),
        name="cafe-purchase-receipt-detail",
    ),
    path(
        "<str:cafe_slug>/purchase-receipts/<int:pk>/void/",
        PurchaseReceiptViewSet.as_view({"post": "void"}),
        name="cafe-purchase-receipt-void",
    ),
]
