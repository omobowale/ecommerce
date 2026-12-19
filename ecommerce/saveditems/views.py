from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from productSystem.models import Product
from .models import SavedItem
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib import messages
from django.views.decorators.http import require_POST


# Create your views here.

@login_required
def saved_list(request):
    
    # 1. Get this user's saved items. 
    saved_items = request.user.saved_items
    
    return render(request, "saved_items.html", {"saved_items": saved_items.all()})

@login_required
@require_POST
def save_item(request, productId):
    # find the product that has that id
    product = Product.objects.get(id=productId)
    
    if not product:
        pass
    
    else:
        # 2. Save it for this user (never creates a duplicate)
        saved_item, created = SavedItem.objects.get_or_create(user=request.user, product=product) 
        if created:
            # 3. Message that base.html shows as a toast on the next page
            messages.success(request, f"Saved {product.name} for later", extra_tags="saved")
        else:
            messages.info(request, f"Item already added")
            
    # 4. Go back to the page the button was on, but only if that address is on this site
    next_url = request.POST.get("next")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = product.get_absolute_url()
    return redirect(next_url)
    
       
       
    