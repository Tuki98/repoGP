from flask import Blueprint, request, jsonify, Response
from flask_jwt_extended import jwt_required
from models import db, Bundle, SalesOrder, InternalCredit, ProcessFlow, Location
from middleware import requires_any_role, admin_required, log_audit
from utils.reports import (
    generate_excel_report, generate_pdf_report,
    sales_to_dataframe, credits_to_dataframe, bundles_to_dataframe
)
from datetime import datetime
import io
import qrcode
from PIL import Image

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/sales', methods=['GET'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE')
def sales_report():
    try:
        query = SalesOrder.query
        
        if request.args.get('seller'):
            query = query.filter_by(seller_location=request.args.get('seller'))
        
        if request.args.get('status'):
            query = query.filter_by(status=request.args.get('status'))
        
        if request.args.get('from'):
            from_date = datetime.strptime(request.args.get('from'), '%Y-%m-%d')
            query = query.filter(SalesOrder.created_at >= from_date)
        
        if request.args.get('to'):
            to_date = datetime.strptime(request.args.get('to'), '%Y-%m-%d')
            query = query.filter(SalesOrder.created_at <= to_date)
        
        orders = query.order_by(SalesOrder.created_at.desc()).all()
        
        format_type = request.args.get('format', 'json').lower()
        
        if format_type == 'excel':
            df = sales_to_dataframe(orders)
            output = io.BytesIO()
            with io.BytesIO() as output:
                df.to_excel(output, index=False, sheet_name='Sales Report')
                output.seek(0)
                excel_data = output.getvalue()
            
            return Response(
                excel_data,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                headers={'Content-Disposition': 'attachment; filename=sales_report.xlsx'}
            )
        
        elif format_type == 'pdf':
            df = sales_to_dataframe(orders)
            columns = list(df.columns)
            data = df.values.tolist()
            
            pdf_data = generate_pdf_report('Sales Report', data, columns)
            
            return Response(
                pdf_data,
                mimetype='application/pdf',
                headers={'Content-Disposition': 'attachment; filename=sales_report.pdf'}
            )
        
        else:
            return jsonify({
                'sales_orders': [o.to_dict() for o in orders],
                'total': len(orders),
                'summary': {
                    'total_orders': len(orders),
                    'total_amount': sum(o.total_amount for o in orders),
                    'total_pieces': sum(o.total_pieces for o in orders),
                    'third_party_orders': len([o for o in orders if o.is_third_party]),
                    'pending_orders': len([o for o in orders if o.status == 'PENDING'])
                }
            }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/credits', methods=['GET'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE')
def credits_report():
    try:
        query = InternalCredit.query
        
        if request.args.get('status'):
            query = query.filter_by(status=request.args.get('status'))
        
        if request.args.get('debtor'):
            query = query.filter_by(debtor_location=request.args.get('debtor'))
        
        if request.args.get('creditor'):
            query = query.filter_by(creditor_owned_by=request.args.get('creditor'))
        
        credits = query.order_by(InternalCredit.created_at.desc()).all()
        
        format_type = request.args.get('format', 'json').lower()
        
        if format_type == 'excel':
            df = credits_to_dataframe(credits)
            output = io.BytesIO()
            df.to_excel(output, index=False, sheet_name='Credits Report')
            output.seek(0)
            
            return Response(
                output.getvalue(),
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                headers={'Content-Disposition': 'attachment; filename=credits_report.xlsx'}
            )
        
        elif format_type == 'pdf':
            df = credits_to_dataframe(credits)
            columns = list(df.columns)
            data = df.values.tolist()
            
            pdf_data = generate_pdf_report('Internal Credits Report', data, columns)
            
            return Response(
                pdf_data,
                mimetype='application/pdf',
                headers={'Content-Disposition': 'attachment; filename=credits_report.pdf'}
            )
        
        else:
            return jsonify({
                'internal_credits': [c.to_dict() for c in credits],
                'total': len(credits),
                'summary': {
                    'total_credits': len(credits),
                    'total_amount': sum(c.amount for c in credits),
                    'pending_count': len([c for c in credits if c.status == 'PENDING']),
                    'pending_amount': sum(c.amount for c in credits if c.status == 'PENDING')
                }
            }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/bundle/<lot_id>/trace', methods=['GET'])
@jwt_required()
def bundle_trace(lot_id):
    try:
        bundle = Bundle.query.filter_by(lot_id=lot_id).first()
        if not bundle:
            return jsonify({'error': 'Bundle not found'}), 404
        
        process_flows = ProcessFlow.query.filter(
            (ProcessFlow.from_lot_id == lot_id) | (ProcessFlow.to_lot_id == lot_id)
        ).order_by(ProcessFlow.created_at.asc()).all()
        
        related_lot_ids = set()
        for pf in process_flows:
            if pf.from_lot_id:
                related_lot_ids.add(pf.from_lot_id)
            if pf.to_lot_id:
                related_lot_ids.add(pf.to_lot_id)
        
        related_bundles = Bundle.query.filter(Bundle.lot_id.in_(related_lot_ids)).all()
        
        sales = SalesOrder.query.filter(
            SalesOrder.lot_ids.contains([lot_id])
        ).all()
        
        return jsonify({
            'bundle': bundle.to_dict(include_history=True),
            'trace': {
                'process_flows': [pf.to_dict() for pf in process_flows],
                'related_bundles': [b.to_dict() for b in related_bundles],
                'sales_orders': [s.to_dict() for s in sales]
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/inventory', methods=['GET'])
@jwt_required()
@requires_any_role('ADMIN', 'OFFICE')
def inventory_report():
    try:
        query = Bundle.query.filter_by(is_active=True)
        
        if request.args.get('owned_by'):
            query = query.filter_by(owned_by=request.args.get('owned_by'))
        
        if request.args.get('location'):
            query = query.filter_by(location=request.args.get('location'))
        
        if request.args.get('status'):
            query = query.filter_by(status=request.args.get('status'))
        
        bundles = query.order_by(Bundle.created_at.desc()).all()
        
        format_type = request.args.get('format', 'json').lower()
        
        if format_type == 'excel':
            df = bundles_to_dataframe(bundles)
            output = io.BytesIO()
            df.to_excel(output, index=False, sheet_name='Inventory Report')
            output.seek(0)
            
            return Response(
                output.getvalue(),
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                headers={'Content-Disposition': 'attachment; filename=inventory_report.xlsx'}
            )
        
        elif format_type == 'pdf':
            df = bundles_to_dataframe(bundles)
            columns = list(df.columns)
            data = df.values.tolist()
            
            pdf_data = generate_pdf_report('Inventory Report', data, columns)
            
            return Response(
                pdf_data,
                mimetype='application/pdf',
                headers={'Content-Disposition': 'attachment; filename=inventory_report.pdf'}
            )
        
        else:
            by_location = {}
            by_owner = {}
            by_status = {}
            
            for b in bundles:
                if b.location not in by_location:
                    by_location[b.location] = {'count': 0, 'pieces': 0}
                by_location[b.location]['count'] += 1
                by_location[b.location]['pieces'] += b.real_pieces
                
                if b.owned_by not in by_owner:
                    by_owner[b.owned_by] = {'count': 0, 'pieces': 0}
                by_owner[b.owned_by]['count'] += 1
                by_owner[b.owned_by]['pieces'] += b.real_pieces
                
                if b.status not in by_status:
                    by_status[b.status] = {'count': 0, 'pieces': 0}
                by_status[b.status]['count'] += 1
                by_status[b.status]['pieces'] += b.real_pieces
            
            return jsonify({
                'bundles': [b.to_dict() for b in bundles],
                'total': len(bundles),
                'total_pieces': sum(b.real_pieces for b in bundles),
                'summary': {
                    'by_location': by_location,
                    'by_owner': by_owner,
                    'by_status': by_status
                }
            }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/locations', methods=['GET'])
@jwt_required()
def get_locations():
    try:
        locations = Location.query.filter_by(is_active=True).all()
        return jsonify({
            'locations': [l.to_dict() for l in locations],
            'total': len(locations)
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/locations', methods=['POST'])
@jwt_required()
@admin_required
def create_location():
    try:
        data = request.get_json()
        
        if not data.get('code') or not data.get('name'):
            return jsonify({'error': 'Code and name are required'}), 400
        
        existing = Location.query.filter_by(code=data['code']).first()
        if existing:
            return jsonify({'error': 'Location code already exists'}), 400
        
        location = Location(
            code=data['code'],
            name=data['name'],
            address=data.get('address')
        )
        
        db.session.add(location)
        db.session.commit()
        
        log_audit('CREATE', 'Location', location.code, None, location.to_dict())
        
        return jsonify({
            'message': 'Location created successfully',
            'location': location.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/stats/dashboard', methods=['GET'])
@jwt_required()
def dashboard_stats():
    try:
        total_bundles = Bundle.query.filter_by(is_active=True).count()
        total_pieces = db.session.query(db.func.sum(Bundle.real_pieces)).filter(
            Bundle.is_active == True
        ).scalar() or 0
        
        grp_bundles = Bundle.query.filter_by(is_active=True, owned_by='GRP').count()
        grp_pieces = db.session.query(db.func.sum(Bundle.real_pieces)).filter(
            Bundle.is_active == True,
            Bundle.owned_by == 'GRP'
        ).scalar() or 0
        
        pending_credits = InternalCredit.query.filter_by(status='PENDING').count()
        pending_credit_amount = db.session.query(db.func.sum(InternalCredit.amount)).filter(
            InternalCredit.status == 'PENDING'
        ).scalar() or 0
        
        pending_orders = SalesOrder.query.filter_by(status='PENDING').count()
        third_party_pending = SalesOrder.query.filter_by(
            status='PENDING',
            is_third_party=True
        ).count()
        
        status_counts = db.session.query(
            Bundle.status,
            db.func.count(Bundle.id)
        ).filter(Bundle.is_active == True).group_by(Bundle.status).all()
        
        location_counts = db.session.query(
            Bundle.location,
            db.func.count(Bundle.id),
            db.func.sum(Bundle.real_pieces)
        ).filter(Bundle.is_active == True).group_by(Bundle.location).all()
        
        return jsonify({
            'inventory': {
                'total_bundles': total_bundles,
                'total_pieces': int(total_pieces),
                'grp_bundles': grp_bundles,
                'grp_pieces': int(grp_pieces)
            },
            'credits': {
                'pending_count': pending_credits,
                'pending_amount': float(pending_credit_amount)
            },
            'orders': {
                'pending_count': pending_orders,
                'third_party_pending': third_party_pending
            },
            'by_status': {status: count for status, count in status_counts},
            'by_location': {
                loc: {'bundles': count, 'pieces': int(pieces or 0)}
                for loc, count, pieces in location_counts
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@reports_bp.route('/labels/<lot_id>/reprint', methods=['POST'])
@jwt_required()
@admin_required
def reprint_label(lot_id):
    try:
        from models import LabelReprint
        
        bundle = Bundle.query.filter_by(lot_id=lot_id).first()
        if not bundle:
            return jsonify({'error': 'Bundle not found'}), 404
        
        data = request.get_json() or {}
        
        reprint = LabelReprint(
            lot_id=lot_id,
            reason=data.get('reason', 'Admin reprint'),
            reprinted_by=get_jwt_identity()
        )
        db.session.add(reprint)
        db.session.commit()
        
        log_audit('REPRINT_LABEL', 'Bundle', lot_id)
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(f"LOT:{lot_id}|OWNER:{bundle.owned_by}|LOC:{bundle.location}|PCS:{bundle.real_pieces}")
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        img_buffer = io.BytesIO()
        img.save(img_buffer, format='PNG')
        img_buffer.seek(0)
        
        import base64
        qr_base64 = base64.b64encode(img_buffer.getvalue()).decode()
        
        return jsonify({
            'message': 'Label reprinted successfully',
            'bundle': bundle.to_dict(),
            'qr_code': f"data:image/png;base64,{qr_base64}",
            'reprint_id': reprint.id
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


def get_jwt_identity():
    from flask_jwt_extended import get_jwt_identity as jwt_get_identity
    return jwt_get_identity()
