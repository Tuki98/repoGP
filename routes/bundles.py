from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Bundle, ProcessFlow, ItemMaster
from middleware import requires_any_role, log_audit, get_current_user_id
from utils.validators import (
    validate_unique_lot_id, validate_lot_id_exists, validate_split_balance,
    validate_merge_bundles, validate_required_fields, ValidationError
)
from datetime import datetime
import uuid

bundles_bp = Blueprint('bundles', __name__)


@bundles_bp.route('', methods=['GET'])
@jwt_required()
def get_bundles():
    try:
        query = Bundle.query.filter_by(is_active=True)
        
        if request.args.get('owned_by'):
            query = query.filter_by(owned_by=request.args.get('owned_by'))
        
        if request.args.get('location'):
            query = query.filter_by(location=request.args.get('location'))
        
        if request.args.get('status'):
            query = query.filter_by(status=request.args.get('status'))
        
        if request.args.get('lot_id'):
            query = query.filter(Bundle.lot_id.ilike(f"%{request.args.get('lot_id')}%"))
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        per_page = min(per_page, 100)
        
        pagination = query.order_by(Bundle.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'bundles': [b.to_dict() for b in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@bundles_bp.route('', methods=['POST'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def create_bundle():
    try:
        data = request.get_json()
        validate_required_fields(data, ['lot_id', 'owned_by', 'location'])
        validate_unique_lot_id(data['lot_id'])
        
        item_master_id = data.get('item_master_id')
        if item_master_id:
            item_master = ItemMaster.query.get(item_master_id)
            if not item_master:
                return jsonify({'error': 'Item master not found'}), 404
        
        bundle = Bundle(
            lot_id=data['lot_id'],
            item_master_id=item_master_id,
            owned_by=data['owned_by'],
            location=data['location'],
            status=data.get('status', 'RAW'),
            real_pieces=data.get('real_pieces', 0),
            notes=data.get('notes'),
            transformation_history=[{
                'action': 'CREATED',
                'timestamp': datetime.utcnow().isoformat(),
                'user_id': get_current_user_id()
            }],
            created_by=get_current_user_id()
        )
        
        db.session.add(bundle)
        db.session.commit()
        
        log_audit('CREATE', 'Bundle', bundle.lot_id, None, bundle.to_dict())
        
        return jsonify({
            'message': 'Bundle created successfully',
            'bundle': bundle.to_dict()
        }), 201
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@bundles_bp.route('/<lot_id>', methods=['GET'])
@jwt_required()
def get_bundle(lot_id):
    try:
        bundle = Bundle.query.filter_by(lot_id=lot_id).first()
        if not bundle:
            return jsonify({'error': 'Bundle not found'}), 404
        
        process_flows = ProcessFlow.query.filter(
            (ProcessFlow.from_lot_id == lot_id) | (ProcessFlow.to_lot_id == lot_id)
        ).order_by(ProcessFlow.created_at.desc()).all()
        
        return jsonify({
            'bundle': bundle.to_dict(include_history=True),
            'process_flows': [pf.to_dict() for pf in process_flows]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@bundles_bp.route('/<lot_id>', methods=['PUT'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def update_bundle(lot_id):
    try:
        bundle = validate_lot_id_exists(lot_id)
        data = request.get_json()
        old_values = bundle.to_dict()
        
        if 'owned_by' in data:
            bundle.owned_by = data['owned_by']
        if 'status' in data:
            if data['status'] not in Bundle.STATUSES:
                return jsonify({'error': f"Invalid status. Must be one of: {', '.join(Bundle.STATUSES)}"}), 400
            bundle.status = data['status']
        if 'real_pieces' in data:
            bundle.real_pieces = data['real_pieces']
        if 'notes' in data:
            bundle.notes = data['notes']
        if 'item_master_id' in data:
            bundle.item_master_id = data['item_master_id']
        
        history = bundle.transformation_history or []
        history.append({
            'action': 'UPDATED',
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': get_current_user_id(),
            'changes': data
        })
        bundle.transformation_history = history
        
        db.session.commit()
        log_audit('UPDATE', 'Bundle', bundle.lot_id, old_values, bundle.to_dict())
        
        return jsonify({
            'message': 'Bundle updated successfully',
            'bundle': bundle.to_dict()
        }), 200
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@bundles_bp.route('/<lot_id>/transfer', methods=['PUT'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def transfer_bundle(lot_id):
    try:
        bundle = validate_lot_id_exists(lot_id)
        data = request.get_json()
        validate_required_fields(data, ['new_location'])
        
        old_location = bundle.location
        old_values = bundle.to_dict()
        
        bundle.location = data['new_location']
        
        history = bundle.transformation_history or []
        history.append({
            'action': 'TRANSFERRED',
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': get_current_user_id(),
            'from_location': old_location,
            'to_location': data['new_location']
        })
        bundle.transformation_history = history
        
        process_flow = ProcessFlow(
            from_lot_id=lot_id,
            to_lot_id=lot_id,
            type='TRANSFER',
            pieces_in=bundle.real_pieces,
            pieces_out=bundle.real_pieces,
            notes=f"Transferred from {old_location} to {data['new_location']}",
            created_by=get_current_user_id()
        )
        
        db.session.add(process_flow)
        db.session.commit()
        
        log_audit('TRANSFER', 'Bundle', bundle.lot_id, old_values, bundle.to_dict())
        
        return jsonify({
            'message': 'Bundle transferred successfully',
            'bundle': bundle.to_dict(),
            'from_location': old_location,
            'to_location': data['new_location']
        }), 200
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@bundles_bp.route('/<lot_id>/split', methods=['POST'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def split_bundle(lot_id):
    try:
        bundle = validate_lot_id_exists(lot_id)
        data = request.get_json()
        validate_required_fields(data, ['splits'])
        
        splits = data['splits']
        pieces_out = [s.get('pieces', 0) for s in splits]
        validate_split_balance(bundle.real_pieces, pieces_out)
        
        old_values = bundle.to_dict()
        new_bundles = []
        
        for i, split in enumerate(splits):
            new_lot_id = split.get('lot_id') or f"{lot_id}-S{i+1}-{uuid.uuid4().hex[:6].upper()}"
            
            existing = Bundle.query.filter_by(lot_id=new_lot_id).first()
            if existing:
                return jsonify({'error': f"Lot_ID '{new_lot_id}' already exists"}), 400
            
            new_bundle = Bundle(
                lot_id=new_lot_id,
                item_master_id=bundle.item_master_id,
                owned_by=bundle.owned_by,
                location=bundle.location,
                status=bundle.status,
                real_pieces=split['pieces'],
                notes=split.get('notes', f"Split from {lot_id}"),
                transformation_history=[{
                    'action': 'SPLIT_FROM',
                    'source_lot_id': lot_id,
                    'timestamp': datetime.utcnow().isoformat(),
                    'user_id': get_current_user_id()
                }],
                created_by=get_current_user_id()
            )
            db.session.add(new_bundle)
            new_bundles.append(new_bundle)
            
            process_flow = ProcessFlow(
                from_lot_id=lot_id,
                to_lot_id=new_lot_id,
                type='SPLIT',
                pieces_in=bundle.real_pieces,
                pieces_out=split['pieces'],
                notes=f"Split {split['pieces']} pieces from {lot_id}",
                created_by=get_current_user_id()
            )
            db.session.add(process_flow)
        
        bundle.status = 'SPLIT'
        bundle.is_active = False
        history = bundle.transformation_history or []
        history.append({
            'action': 'SPLIT_INTO',
            'new_lot_ids': [nb.lot_id for nb in new_bundles],
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': get_current_user_id()
        })
        bundle.transformation_history = history
        
        db.session.commit()
        
        log_audit('SPLIT', 'Bundle', bundle.lot_id, old_values, {
            'original': bundle.to_dict(),
            'new_bundles': [nb.to_dict() for nb in new_bundles]
        })
        
        return jsonify({
            'message': 'Bundle split successfully',
            'original_bundle': bundle.to_dict(),
            'new_bundles': [nb.to_dict() for nb in new_bundles]
        }), 201
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@bundles_bp.route('/merge', methods=['POST'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE', 'OPERATOR')
def merge_bundles():
    try:
        data = request.get_json()
        validate_required_fields(data, ['lot_ids'])
        
        lot_ids = data['lot_ids']
        if len(lot_ids) < 2:
            return jsonify({'error': 'At least 2 lot_ids required for merge'}), 400
        
        bundles = []
        for lid in lot_ids:
            bundle = Bundle.query.filter_by(lot_id=lid, is_active=True).first()
            if not bundle:
                return jsonify({'error': f"Bundle '{lid}' not found or inactive"}), 404
            bundles.append(bundle)
        
        validate_merge_bundles(bundles)
        
        new_lot_id = data.get('new_lot_id') or f"MERGE-{uuid.uuid4().hex[:8].upper()}"
        existing = Bundle.query.filter_by(lot_id=new_lot_id).first()
        if existing:
            return jsonify({'error': f"Lot_ID '{new_lot_id}' already exists"}), 400
        
        total_pieces = sum(b.real_pieces for b in bundles)
        
        merged_bundle = Bundle(
            lot_id=new_lot_id,
            item_master_id=bundles[0].item_master_id,
            owned_by=bundles[0].owned_by,
            location=bundles[0].location,
            status=bundles[0].status,
            real_pieces=total_pieces,
            notes=data.get('notes', f"Merged from: {', '.join(lot_ids)}"),
            transformation_history=[{
                'action': 'MERGED_FROM',
                'source_lot_ids': lot_ids,
                'timestamp': datetime.utcnow().isoformat(),
                'user_id': get_current_user_id()
            }],
            created_by=get_current_user_id()
        )
        db.session.add(merged_bundle)
        
        for bundle in bundles:
            bundle.status = 'MERGED'
            bundle.is_active = False
            history = bundle.transformation_history or []
            history.append({
                'action': 'MERGED_INTO',
                'target_lot_id': new_lot_id,
                'timestamp': datetime.utcnow().isoformat(),
                'user_id': get_current_user_id()
            })
            bundle.transformation_history = history
            
            process_flow = ProcessFlow(
                from_lot_id=bundle.lot_id,
                to_lot_id=new_lot_id,
                type='MERGE',
                pieces_in=bundle.real_pieces,
                pieces_out=bundle.real_pieces,
                notes=f"Merged into {new_lot_id}",
                created_by=get_current_user_id()
            )
            db.session.add(process_flow)
        
        db.session.commit()
        
        log_audit('MERGE', 'Bundle', new_lot_id, None, {
            'merged_bundle': merged_bundle.to_dict(),
            'source_bundles': [b.to_dict() for b in bundles]
        })
        
        return jsonify({
            'message': 'Bundles merged successfully',
            'merged_bundle': merged_bundle.to_dict(),
            'source_bundles': [b.to_dict() for b in bundles]
        }), 201
        
    except ValidationError as e:
        return jsonify({'error': e.message}), e.status_code
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
