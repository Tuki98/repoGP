from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from models import db, Bundle, ProcessFlow
from middleware import requires_any_role, log_audit, get_current_user_id
from utils.validators import (
    validate_lot_id_exists, validate_transform_sequence,
    validate_required_fields, ValidationError
)
from datetime import datetime

transformations_bp = Blueprint('transformations', __name__)


TRANSFORM_STATUS_MAP = {
    'TREAT': 'TREATED',
    'BW_TAP': 'TFP',
    'BW_PAT': 'FINISHED'
}


@transformations_bp.route('', methods=['GET'])
@jwt_required()
def get_transformations():
    try:
        query = ProcessFlow.query
        
        if request.args.get('from_lot_id'):
            query = query.filter_by(from_lot_id=request.args.get('from_lot_id'))
        
        if request.args.get('to_lot_id'):
            query = query.filter_by(to_lot_id=request.args.get('to_lot_id'))
        
        if request.args.get('type'):
            query = query.filter_by(type=request.args.get('type'))
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
        pagination = query.order_by(ProcessFlow.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'transformations': [t.to_dict() for t in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@transformations_bp.route('', methods=['POST'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def create_transformation():
    try:
        data = request.get_json()
        validate_required_fields(data, ['from_lot_id', 'type'])
        
        transform_type = data['type'].upper()
        if transform_type not in ProcessFlow.TYPES:
            return jsonify({
                'error': f"Invalid type. Must be one of: {', '.join(ProcessFlow.TYPES)}"
            }), 400
        
        from_bundle = validate_lot_id_exists(data['from_lot_id'])
        
        if transform_type in ['TREAT', 'BW_TAP', 'BW_PAT']:
            validate_transform_sequence(from_bundle, transform_type)
        
        to_lot_id = data.get('to_lot_id', data['from_lot_id'])
        
        if to_lot_id != data['from_lot_id']:
            existing = Bundle.query.filter_by(lot_id=to_lot_id).first()
            if existing:
                return jsonify({'error': f"Lot_ID '{to_lot_id}' already exists"}), 400
            
            to_bundle = Bundle(
                lot_id=to_lot_id,
                item_master_id=from_bundle.item_master_id,
                owned_by=from_bundle.owned_by,
                location=from_bundle.location,
                status=TRANSFORM_STATUS_MAP.get(transform_type, from_bundle.status),
                real_pieces=data.get('pieces_out', from_bundle.real_pieces),
                notes=data.get('notes', f"Created from {transform_type} of {data['from_lot_id']}"),
                transformation_history=[{
                    'action': f'CREATED_FROM_{transform_type}',
                    'source_lot_id': data['from_lot_id'],
                    'timestamp': datetime.utcnow().isoformat(),
                    'user_id': get_current_user_id()
                }],
                created_by=get_current_user_id()
            )
            db.session.add(to_bundle)
        else:
            old_status = from_bundle.status
            from_bundle.status = TRANSFORM_STATUS_MAP.get(transform_type, from_bundle.status)
            
            history = from_bundle.transformation_history or []
            history.append({
                'action': transform_type,
                'old_status': old_status,
                'new_status': from_bundle.status,
                'timestamp': datetime.utcnow().isoformat(),
                'user_id': get_current_user_id()
            })
            from_bundle.transformation_history = history
        
        process_flow = ProcessFlow(
            from_lot_id=data['from_lot_id'],
            to_lot_id=to_lot_id,
            type=transform_type,
            pieces_in=data.get('pieces_in', from_bundle.real_pieces),
            pieces_out=data.get('pieces_out', from_bundle.real_pieces),
            notes=data.get('notes'),
            created_by=get_current_user_id()
        )
        db.session.add(process_flow)
        
        db.session.commit()
        
        log_audit('TRANSFORM', 'Bundle', data['from_lot_id'], None, {
            'type': transform_type,
            'to_lot_id': to_lot_id,
            'process_flow': process_flow.to_dict()
        })
        
        result_bundle = Bundle.query.filter_by(lot_id=to_lot_id).first()
        
        return jsonify({
            'message': f'Transformation {transform_type} completed successfully',
            'process_flow': process_flow.to_dict(),
            'bundle': result_bundle.to_dict() if result_bundle else None
        }), 201
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@transformations_bp.route('/<int:id>', methods=['GET'])
@jwt_required()
def get_transformation(id):
    try:
        process_flow = ProcessFlow.query.get(id)
        if not process_flow:
            return jsonify({'error': 'Transformation not found'}), 404
        
        return jsonify({'transformation': process_flow.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
