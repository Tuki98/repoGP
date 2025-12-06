from models import Bundle, ProcessFlow


class ValidationError(Exception):
    def __init__(self, message, status_code=400):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


def validate_unique_lot_id(lot_id):
    if Bundle.query.filter_by(lot_id=lot_id).first():
        raise ValidationError(f"Lot_ID '{lot_id}' already exists")


def validate_lot_id_exists(lot_id):
    bundle = Bundle.query.filter_by(lot_id=lot_id, is_active=True).first()
    if not bundle:
        raise ValidationError(f"Lot_ID '{lot_id}' not found")
    return bundle


def validate_transform_sequence(bundle, transform_type):
    if transform_type == 'BW_PAT' and bundle.status not in ['TREATED', 'TFP']:
        raise ValidationError("BW_PAT requires bundle to be TREATED first")
    
    if transform_type == 'BW_TAP' and bundle.status not in ['RAW', 'TREATED']:
        raise ValidationError("BW_TAP requires bundle to be RAW or TREATED")
    
    if transform_type == 'TREAT' and bundle.status != 'RAW':
        raise ValidationError("TREAT can only be applied to RAW bundles")


def validate_split_balance(from_pieces, to_pieces_list):
    total_out = sum(to_pieces_list)
    if total_out != from_pieces:
        raise ValidationError(
            f"Split balance error: pieces OUT ({total_out}) != pieces IN ({from_pieces})"
        )


def validate_merge_bundles(bundles):
    if len(bundles) < 2:
        raise ValidationError("Merge requires at least 2 bundles")
    
    owners = set(b.owned_by for b in bundles)
    if len(owners) > 1:
        raise ValidationError("Cannot merge bundles with different owners")
    
    locations = set(b.location for b in bundles)
    if len(locations) > 1:
        raise ValidationError("Cannot merge bundles from different locations")
    
    statuses = set(b.status for b in bundles)
    if len(statuses) > 1:
        raise ValidationError("Cannot merge bundles with different statuses")


def validate_third_party_sale(bundle):
    return bundle.owned_by != bundle.location


def validate_role(user_role, required_roles):
    if user_role not in required_roles:
        raise ValidationError(
            f"Access denied. Required role: {', '.join(required_roles)}",
            status_code=403
        )


def validate_required_fields(data, required_fields):
    missing = [f for f in required_fields if f not in data or data[f] is None]
    if missing:
        raise ValidationError(f"Missing required fields: {', '.join(missing)}")


def validate_email(email):
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        raise ValidationError("Invalid email format")


def validate_password(password):
    if len(password) < 6:
        raise ValidationError("Password must be at least 6 characters long")
