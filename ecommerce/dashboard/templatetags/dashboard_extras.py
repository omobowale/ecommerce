from django import template

register = template.Library()

# Font Awesome icon for each model in the "Manage" section; anything else gets the default
MODEL_ICONS = {
    "Product": "fa-box-open",
    "User": "fa-user",
    "Group": "fa-user-group",
}


@register.filter
def model_icon(model):
    """`model` is an entry of the admin's app_list."""
    return MODEL_ICONS.get(model.get("object_name"), "fa-table-list")


@register.filter
def model_count(model):
    """How many records the model has (only models the user may see are in app_list)."""
    model_class = model.get("model")
    return model_class._default_manager.count() if model_class else ""
