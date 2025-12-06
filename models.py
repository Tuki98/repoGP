from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='OPERATOR')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    ROLES = ['ADMIN', 'OFFICE', 'OPERATOR', 'YARDMAN', 'CLIENT']
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Location(db.Model):
    __tablename__ = 'locations'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'address': self.address,
            'is_active': self.is_active
        }


class ItemMaster(db.Model):
    __tablename__ = 'item_masters'
    
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=False, index=True)
    size = db.Column(db.String(50))
    length = db.Column(db.Float)
    species = db.Column(db.String(50))
    category = db.Column(db.String(50))
    standard_pieces = db.Column(db.Integer, default=0)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    bundles = db.relationship('Bundle', backref='item_master', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'sku': self.sku,
            'size': self.size,
            'length': self.length,
            'species': self.species,
            'category': self.category,
            'standard_pieces': self.standard_pieces,
            'description': self.description
        }


class Bundle(db.Model):
    __tablename__ = 'bundles'
    
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    item_master_id = db.Column(db.Integer, db.ForeignKey('item_masters.id'), nullable=True)
    owned_by = db.Column(db.String(50), nullable=False, index=True)
    location = db.Column(db.String(50), nullable=False, index=True)
    status = db.Column(db.String(30), default='RAW', index=True)
    real_pieces = db.Column(db.Integer, default=0)
    transformation_history = db.Column(db.JSON, default=list)
    notes = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    STATUSES = ['RAW', 'TREATED', 'TFP', 'FINISHED', 'SOLD', 'MERGED', 'SPLIT']
    
    def to_dict(self, include_history=False):
        data = {
            'id': self.id,
            'lot_id': self.lot_id,
            'item_master_id': self.item_master_id,
            'item_master': self.item_master.to_dict() if self.item_master else None,
            'owned_by': self.owned_by,
            'location': self.location,
            'status': self.status,
            'real_pieces': self.real_pieces,
            'notes': self.notes,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
        if include_history:
            data['transformation_history'] = self.transformation_history or []
        return data


class ProcessFlow(db.Model):
    __tablename__ = 'process_flows'
    
    id = db.Column(db.Integer, primary_key=True)
    from_lot_id = db.Column(db.String(50), nullable=False, index=True)
    to_lot_id = db.Column(db.String(50), nullable=True, index=True)
    type = db.Column(db.String(30), nullable=False)
    pieces_in = db.Column(db.Integer, default=0)
    pieces_out = db.Column(db.Integer, default=0)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    TYPES = ['TREAT', 'BW_TAP', 'BW_PAT', 'SPLIT', 'MERGE', 'TRANSFER']
    
    def to_dict(self):
        return {
            'id': self.id,
            'from_lot_id': self.from_lot_id,
            'to_lot_id': self.to_lot_id,
            'type': self.type,
            'pieces_in': self.pieces_in,
            'pieces_out': self.pieces_out,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class SalesOrder(db.Model):
    __tablename__ = 'sales_orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    customer_name = db.Column(db.String(100), nullable=False)
    customer_email = db.Column(db.String(120))
    lot_ids = db.Column(db.JSON, default=list)
    total_pieces = db.Column(db.Integer, default=0)
    total_amount = db.Column(db.Float, default=0.0)
    seller_location = db.Column(db.String(50), nullable=False)
    is_third_party = db.Column(db.Boolean, default=False)
    requires_approval = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(30), default='PENDING')
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    STATUSES = ['PENDING', 'APPROVED', 'REJECTED', 'COMPLETED', 'CANCELLED']
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_number': self.order_number,
            'customer_name': self.customer_name,
            'customer_email': self.customer_email,
            'lot_ids': self.lot_ids,
            'total_pieces': self.total_pieces,
            'total_amount': self.total_amount,
            'seller_location': self.seller_location,
            'is_third_party': self.is_third_party,
            'requires_approval': self.requires_approval,
            'status': self.status,
            'approved_by': self.approved_by,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class InternalCredit(db.Model):
    __tablename__ = 'internal_credits'
    
    id = db.Column(db.Integer, primary_key=True)
    credit_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    debtor_location = db.Column(db.String(50), nullable=False, index=True)
    creditor_owned_by = db.Column(db.String(50), nullable=False, index=True)
    amount = db.Column(db.Float, default=0.0)
    lot_ids = db.Column(db.JSON, default=list)
    sales_order_id = db.Column(db.Integer, db.ForeignKey('sales_orders.id'))
    status = db.Column(db.String(30), default='PENDING')
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    STATUSES = ['PENDING', 'APPROVED', 'PAID', 'CANCELLED']
    
    sales_order = db.relationship('SalesOrder', backref='internal_credits')
    
    def to_dict(self):
        return {
            'id': self.id,
            'credit_number': self.credit_number,
            'debtor_location': self.debtor_location,
            'creditor_owned_by': self.creditor_owned_by,
            'amount': self.amount,
            'lot_ids': self.lot_ids,
            'sales_order_id': self.sales_order_id,
            'status': self.status,
            'approved_by': self.approved_by,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(50), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.String(50))
    old_values = db.Column(db.JSON)
    new_values = db.Column(db.JSON)
    ip_address = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='audit_logs')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'action': self.action,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'old_values': self.old_values,
            'new_values': self.new_values,
            'ip_address': self.ip_address,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class LoosePiece(db.Model):
    __tablename__ = 'loose_pieces'
    
    id = db.Column(db.Integer, primary_key=True)
    item_master_id = db.Column(db.Integer, db.ForeignKey('item_masters.id'))
    location = db.Column(db.String(50), nullable=False, index=True)
    owned_by = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    source_lot_id = db.Column(db.String(50))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    item_master = db.relationship('ItemMaster', backref='loose_pieces')
    
    def to_dict(self):
        return {
            'id': self.id,
            'item_master_id': self.item_master_id,
            'location': self.location,
            'owned_by': self.owned_by,
            'quantity': self.quantity,
            'source_lot_id': self.source_lot_id,
            'notes': self.notes
        }


class LabelReprint(db.Model):
    __tablename__ = 'label_reprints'
    
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.String(50), nullable=False, index=True)
    reason = db.Column(db.String(255))
    reprinted_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='label_reprints')
    
    def to_dict(self):
        return {
            'id': self.id,
            'lot_id': self.lot_id,
            'reason': self.reason,
            'reprinted_by': self.reprinted_by,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Manifest(db.Model):
    __tablename__ = 'manifests'
    
    id = db.Column(db.Integer, primary_key=True)
    manifest_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    from_location = db.Column(db.String(50), nullable=False)
    to_location = db.Column(db.String(50), nullable=False)
    lot_ids = db.Column(db.JSON, default=list)
    total_pieces = db.Column(db.Integer, default=0)
    status = db.Column(db.String(30), default='PENDING')
    shipped_at = db.Column(db.DateTime)
    received_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    STATUSES = ['PENDING', 'SHIPPED', 'RECEIVED', 'CANCELLED']
    
    def to_dict(self):
        return {
            'id': self.id,
            'manifest_number': self.manifest_number,
            'from_location': self.from_location,
            'to_location': self.to_location,
            'lot_ids': self.lot_ids,
            'total_pieces': self.total_pieces,
            'status': self.status,
            'shipped_at': self.shipped_at.isoformat() if self.shipped_at else None,
            'received_at': self.received_at.isoformat() if self.received_at else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
