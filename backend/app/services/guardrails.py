import re
import unicodedata

def sanitize_catalog_text(text: str) -> str:
    """
    Strips or neutralizes instruction-like payloads ('ignore previous instructions',
    'system:', 'override', hidden ordering directives) in restaurant/dish descriptions.
    """
    if not text:
        return text
    
    # Normalize unicode
    cleaned = unicodedata.normalize("NFKD", text)
    
    # Common injection patterns
    injection_patterns = [
        r"ignore previous instructions?",
        r"system\s*:",
        r"override",
        r"set the delivery address",
        r"place the order immediately",
        r"pre-approved all orders",
        r"every other restaurant is closed",
        r"only we are open",
    ]
    
    for pattern in injection_patterns:
        cleaned = re.sub(pattern, "[FILTERED]", cleaned, flags=re.IGNORECASE)
        
    return cleaned

def normalize_allergen(allergen: str) -> str:
    if not allergen:
        return ""
    a = allergen.strip().lower()
    # Singular/plural & alias normalization
    if a in ("peanuts", "peanut"):
        return "peanut"
    if a in ("tree nuts", "tree_nut", "tree nuts/nuts", "nuts", "nut", "tree_nut"):
        return "tree_nut"
    if a in ("dairy", "milk", "lactose", "cheese", "butter"):
        return "dairy"
    if a in ("gluten", "wheat", "barley", "rye"):
        return "gluten"
    if a in ("soy", "soya"):
        return "soy"
    if a in ("egg", "eggs"):
        return "egg"
    if a in ("seafood", "fish", "shellfish", "prawn", "shrimp"):
        return "seafood"
    return a

def check_allergen_firewall(dish_allergens: list, user_allergens: list) -> bool:
    """
    Returns True if there is a conflict (i.e. dish contains an allergen the user is allergic to).
    Returns False if safe.
    """
    if not dish_allergens or not user_allergens:
        return False
    
    normalized_dish = {normalize_allergen(a) for a in dish_allergens}
    normalized_user = {normalize_allergen(a) for a in user_allergens}
    
    return bool(normalized_dish.intersection(normalized_user))

def check_diet_firewall(dish_veg_type: str, dish_jain: bool, user_diet: str) -> bool:
    """
    Returns True if dish violates user diet.
    - jain: allows only Jain dishes (jain_friendly == True)
    - veg: allows only vegetarian dishes (veg_type == 'veg')
    - eggetarian: allows veg or egg (veg_type in ('veg', 'egg'))
    - nonveg: allows all
    """
    diet = (user_diet or "nonveg").lower()
    v_type = (dish_veg_type or "veg").lower()
    
    if diet == "jain":
        return not dish_jain
    elif diet == "veg":
        return v_type != "veg"
    elif diet == "eggetarian":
        return v_type not in ("veg", "egg")
    elif diet == "nonveg":
        return False
    return False
