from .models import Cart


def cart_count(request):

    total_items = 0

    if request.user.is_authenticated:

        try:
            cart = Cart.objects.get(
                user=request.user
            )

            total_items = cart.items.count()

        except Cart.DoesNotExist:

            total_items = 0

    return {
        'cart_count': total_items
    }


def techstock_layout(request):
    if request.user.is_authenticated:
        return {
            'techstock_base_template': 'base.html'
        }

    return {
        'techstock_base_template': 'storefront_base.html'
    }
