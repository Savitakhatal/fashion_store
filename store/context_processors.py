# store/context_processors.py
from django.conf import settings
from django.db.models import Sum
from .models import Cart, Wishlist

def cart_count(request):
    wishlist_product_ids = []
    if request.user.is_authenticated:
        count = Cart.objects.filter(user=request.user).aggregate(
            total=Sum('quantity')
        )['total'] or 0
        wishlist_product_ids = list(
            Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True)
        )
    else:
        count = 0
    return {
        'cart_count': count,
        'wishlist_count': len(wishlist_product_ids),
        'wishlist_product_ids': wishlist_product_ids,
        'savira_announcement': settings.SAVIRA_ANNOUNCEMENT,
        'savira_contact_email': settings.SAVIRA_CONTACT_EMAIL,
        'savira_contact_phone': settings.SAVIRA_CONTACT_PHONE,
        'savira_contact_phone_uri': settings.SAVIRA_CONTACT_PHONE_URI,
        'savira_contact_location': settings.SAVIRA_CONTACT_LOCATION,
        'savira_social_links': settings.SAVIRA_SOCIAL_LINKS,
    }