from functools import wraps
from flask import jsonify, request
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity, get_jwt
from models import User, AuditLog, db


def requires_role(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            user_role = claims.get('role', '')
            
            if user_role not in roles:
                return jsonify({
                    'error': 'Access denied',
                    'message': f'Required role: {", ".join(roles)}. Your role: {user_role}'
                }), 403
            
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def requires_any_role(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            user_role = claims.get('role', '')
            
            if user_role not in roles:
                return jsonify({
                    'error': 'Access denied',
                    'message': f'Required one of roles: {", ".join(roles)}. Your role: {user_role}'
                }), 403
            
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        if claims.get('role') != 'ADMIN':
            return jsonify({
                'error': 'Access denied',
                'message': 'Admin privileges required'
            }), 403
        return fn(*args, **kwargs)
    return wrapper


def office_or_admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        if claims.get('role') not in ['ADMIN', 'OFFICE']:
            return jsonify({
                'error': 'Access denied',
                'message': 'Office or Admin privileges required'
            }), 403
        return fn(*args, **kwargs)
    return wrapper


def log_audit(action, entity_type, entity_id=None, old_values=None, new_values=None):
    try:
        verify_jwt_in_request(optional=True)
        user_id = None
        try:
            identity = get_jwt_identity()
            user_id = int(identity) if identity else None
        except:
            pass
        
        audit = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            old_values=old_values,
            new_values=new_values,
            ip_address=request.remote_addr if request else None
        )
        db.session.add(audit)
        db.session.commit()
    except Exception as e:
        print(f"Audit log error: {e}")


def get_current_user():
    try:
        verify_jwt_in_request()
        user_id = get_jwt_identity()
        return User.query.get(int(user_id))
    except:
        return None


def get_current_user_id():
    try:
        verify_jwt_in_request()
        identity = get_jwt_identity()
        return int(identity) if identity else None
    except:
        return None


def get_current_user_role():
    try:
        verify_jwt_in_request()
        claims = get_jwt()
        return claims.get('role')
    except:
        return None
