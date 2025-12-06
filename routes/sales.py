from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Bundle, SalesOrder, InternalCredit
from middleware import requires_any_role, admin_required, office_or_admin_required, log_audit, get_current_user_id
from utils.validators import validate_required_fields, ValidationError
from datetime import datetime
import uuid

sales_bp = Blueprint('sales', __name__)


def generate_order_number():
    return f"SO-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


def generate_credit_number():
    return f"IC-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


@sales_bp.route('', methods=['GET'])
@jwt_required()
def get_sales_orders():
    try:
        query = SalesOrder.query
        
        if request.args.get('seller'):
            query = query.filter_by(seller_location=request.args.get('seller'))
        
        if request.args.get('status'):
            query = query.filter_by(status=request.args.get('status'))
        
        if request.args.get('is_third_party'):
            is_third = request.args.get('is_third_party').lower() == 'true'
            query = query.filter_by(is_third_party=is_third)
        
        if request.args.get('from_date'):
            from_date = datetime.strptime(request.args.get('from_date'), '%Y-%m-%d')
            query = query.filter(SalesOrder.created_at >= from_date)
        
        if request.args.get('to_date'):
            to_date = datetime.strptime(request.args.get('to_date'), '%Y-%m-%d')
            query = query.filter(SalesOrder.created_at <= to_date)
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
        pagination = query.order_by(SalesOrder.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'sales_orders': [so.to_dict() for so in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@sales_bp.route('', methods=['POST'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def create_sales_order():
    try:
        data = request.get_json()
        validate_required_fields(data, ['customer_name', 'lot_ids', 'seller_location'])
        
        lot_ids = data['lot_ids']
        bundles = []
        total_pieces = 0
        is_third_party = False
        third_party_owners = set()
        
        for lot_id in lot_ids:
            bundle = Bundle.query.filter_by(lot_id=lot_id, is_active=True).first()
            if not bundle:
                return jsonify({'error': f"Bundle '{lot_id}' not found or inactive"}), 404
            
            if bundle.owned_by != data['seller_location']:
                is_third_party = True
                third_party_owners.add(bundle.owned_by)
            
            bundles.append(bundle)
            total_pieces += bundle.real_pieces
        
        order = SalesOrder(
            order_number=generate_order_number(),
            customer_name=data['customer_name'],
            customer_email=data.get('customer_email'),
            lot_ids=lot_ids,
            total_pieces=total_pieces,
            total_amount=data.get('total_amount', 0.0),
            seller_location=data['seller_location'],
            is_third_party=is_third_party,
            requires_approval=is_third_party,
            status='PENDING' if is_third_party else 'APPROVED',
            notes=data.get('notes'),
            created_by=get_current_user_id()
        )
        
        if not is_third_party:
            order.approved_by = get_current_user_id()
            order.approved_at = datetime.utcnow()
            
            for bundle in bundles:
                bundle.status = 'SOLD'
                history = bundle.transformation_history or []
                history.append({
                    'action': 'SOLD',
                    'order_number': order.order_number,
                    'timestamp': datetime.utcnow().isoformat(),
                    'user_id': get_current_user_id()
                })
                bundle.transformation_history = history
        
        db.session.add(order)
        db.session.commit()
        
        log_audit('CREATE', 'SalesOrder', order.order_number, None, order.to_dict())
        
        response_data = {
            'message': 'Sales order created successfully',
            'sales_order': order.to_dict()
        }
        
        if is_third_party:
            response_data['warning'] = 'This order involves third-party inventory and requires approval'
            response_data['third_party_owners'] = list(third_party_owners)
        
        return jsonify(response_data), 201
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@sales_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
def get_sales_order(order_id):
    try:
        order = SalesOrder.query.get(order_id)
        if not order:
            return jsonify({'error': 'Sales order not found'}), 404
        
        bundles = []
        for lot_id in (order.lot_ids or []):
            bundle = Bundle.query.filter_by(lot_id=lot_id).first()
            if bundle:
                bundles.append(bundle.to_dict())
        
        credits = InternalCredit.query.filter_by(sales_order_id=order_id).all()
        
        return jsonify({
            'sales_order': order.to_dict(),
            'bundles': bundles,
            'internal_credits': [c.to_dict() for c in credits]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@sales_bp.route('/<int:order_id>/approve', methods=['POST'])
@jwt_required()
@office_or_admin_required
def approve_sales_order(order_id):
    try:
        order = SalesOrder.query.get(order_id)
        if not order:
            return jsonify({'error': 'Sales order not found'}), 404
        
        if order.status != 'PENDING':
            return jsonify({'error': f"Cannot approve order with status '{order.status}'"}), 400
        
        old_values = order.to_dict()
        
        order.status = 'APPROVED'
        order.approved_by = get_current_user_id()
        order.approved_at = datetime.utcnow()
        
        created_credits = []
        
        if order.is_third_party:
            owner_bundles = {}
            for lot_id in (order.lot_ids or []):
                bundle = Bundle.query.filter_by(lot_id=lot_id).first()
                if bundle and bundle.owned_by != order.seller_location:
                    if bundle.owned_by not in owner_bundles:
                        owner_bundles[bundle.owned_by] = []
                    owner_bundles[bundle.owned_by].append(bundle)
            
            for owner, bundles in owner_bundles.items():
                total_pieces = sum(b.real_pieces for b in bundles)
                amount_per_piece = order.total_amount / order.total_pieces if order.total_pieces > 0 else 0
                credit_amount = amount_per_piece * total_pieces
                
                credit = InternalCredit(
                    credit_number=generate_credit_number(),
                    debtor_location=order.seller_location,
                    creditor_owned_by=owner,
                    amount=credit_amount,
                    lot_ids=[b.lot_id for b in bundles],
                    sales_order_id=order.id,
                    status='PENDING',
                    notes=f"Auto-generated from order {order.order_number}"
                )
                db.session.add(credit)
                created_credits.append(credit)
        
        for lot_id in (order.lot_ids or []):
            bundle = Bundle.query.filter_by(lot_id=lot_id).first()
            if bundle:
                bundle.status = 'SOLD'
                history = bundle.transformation_history or []
                history.append({
                    'action': 'SOLD',
                    'order_number': order.order_number,
                    'approved_by': get_current_user_id(),
                    'timestamp': datetime.utcnow().isoformat()
                })
                bundle.transformation_history = history
        
        db.session.commit()
        
        log_audit('APPROVE', 'SalesOrder', order.order_number, old_values, order.to_dict())
        
        return jsonify({
            'message': 'Sales order approved successfully',
            'sales_order': order.to_dict(),
            'internal_credits': [c.to_dict() for c in created_credits]
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@sales_bp.route('/<int:order_id>/reject', methods=['POST'])
@jwt_required()
@office_or_admin_required
def reject_sales_order(order_id):
    try:
        order = SalesOrder.query.get(order_id)
        if not order:
            return jsonify({'error': 'Sales order not found'}), 404
        
        if order.status != 'PENDING':
            return jsonify({'error': f"Cannot reject order with status '{order.status}'"}), 400
        
        data = request.get_json() or {}
        
        old_values = order.to_dict()
        order.status = 'REJECTED'
        order.notes = (order.notes or '') + f"\nRejection reason: {data.get('reason', 'No reason provided')}"
        
        db.session.commit()
        
        log_audit('REJECT', 'SalesOrder', order.order_number, old_values, order.to_dict())
        
        return jsonify({
            'message': 'Sales order rejected',
            'sales_order': order.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@sales_bp.route('/internal-credits', methods=['GET'])
@jwt_required()
def get_internal_credits():
    try:
        query = InternalCredit.query
        
        if request.args.get('status'):
            query = query.filter_by(status=request.args.get('status'))
        
        if request.args.get('debtor'):
            query = query.filter_by(debtor_location=request.args.get('debtor'))
        
        if request.args.get('creditor'):
            query = query.filter_by(creditor_owned_by=request.args.get('creditor'))
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
        pagination = query.order_by(InternalCredit.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'internal_credits': [ic.to_dict() for ic in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@sales_bp.route('/internal-credits/<int:credit_id>/approve', methods=['POST'])
@jwt_required()
@admin_required
def approve_internal_credit(credit_id):
    try:
        credit = InternalCredit.query.get(credit_id)
        if not credit:
            return jsonify({'error': 'Internal credit not found'}), 404
        
        if credit.status != 'PENDING':
            return jsonify({'error': f"Cannot approve credit with status '{credit.status}'"}), 400
        
        old_values = credit.to_dict()
        credit.status = 'APPROVED'
        credit.approved_by = get_current_user_id()
        credit.approved_at = datetime.utcnow()
        
        db.session.commit()
        
        log_audit('APPROVE', 'InternalCredit', credit.credit_number, old_values, credit.to_dict())
        
        return jsonify({
            'message': 'Internal credit approved',
            'internal_credit': credit.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@sales_bp.route('/internal-credits/<int:credit_id>/mark-paid', methods=['POST'])
@jwt_required()
@admin_required
def mark_credit_paid(credit_id):
    try:
        credit = InternalCredit.query.get(credit_id)
        if not credit:
            return jsonify({'error': 'Internal credit not found'}), 404
        
        if credit.status not in ['PENDING', 'APPROVED']:
            return jsonify({'error': f"Cannot mark as paid credit with status '{credit.status}'"}), 400
        
        old_values = credit.to_dict()
        credit.status = 'PAID'
        
        db.session.commit()
        
        log_audit('MARK_PAID', 'InternalCredit', credit.credit_number, old_values, credit.to_dict())
        
        return jsonify({
            'message': 'Internal credit marked as paid',
            'internal_credit': credit.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
