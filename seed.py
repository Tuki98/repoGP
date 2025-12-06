#!/usr/bin/env python3
import os
import sys
from datetime import datetime

os.environ.setdefault('FLASK_ENV', 'development')

from app import create_app
from models import db, User, Location, ItemMaster, Bundle, SalesOrder, InternalCredit, ProcessFlow

def seed_database():
    app = create_app()
    
    with app.app_context():
        print("Creating database tables...")
        db.create_all()
        
        print("Seeding users...")
        users_data = [
            {"username": "admin", "email": "admin@test.com", "password": "admin123", "role": "ADMIN"},
            {"username": "office", "email": "office@test.com", "password": "office123", "role": "OFFICE"},
            {"username": "operator", "email": "operator@test.com", "password": "op123", "role": "OPERATOR"},
            {"username": "yardman", "email": "yardman@test.com", "password": "yard123", "role": "YARDMAN"},
            {"username": "client", "email": "client@test.com", "password": "client123", "role": "CLIENT"}
        ]
        
        for user_data in users_data:
            existing = User.query.filter_by(email=user_data['email']).first()
            if not existing:
                user = User(
                    username=user_data['username'],
                    email=user_data['email'],
                    role=user_data['role']
                )
                user.set_password(user_data['password'])
                db.session.add(user)
                print(f"  Created user: {user_data['email']} ({user_data['role']})")
            else:
                print(f"  User already exists: {user_data['email']}")
        
        print("\nSeeding locations...")
        locations_data = [
            {"code": "GRP_SEBREE", "name": "GRP Sebree", "address": "Sebree, KY"},
            {"code": "GRP_MAIN", "name": "GRP Main Warehouse", "address": "Main Office"},
            {"code": "LCP", "name": "LCP Location", "address": "LCP Facility"},
            {"code": "CUSTOMER_A", "name": "Customer A Warehouse", "address": "Customer A Site"},
            {"code": "CUSTOMER_B", "name": "Customer B Warehouse", "address": "Customer B Site"}
        ]
        
        for loc_data in locations_data:
            existing = Location.query.filter_by(code=loc_data['code']).first()
            if not existing:
                location = Location(**loc_data)
                db.session.add(location)
                print(f"  Created location: {loc_data['code']}")
            else:
                print(f"  Location already exists: {loc_data['code']}")
        
        print("\nSeeding item masters...")
        items_data = [
            {"sku": "TFP-4X4-10", "size": "4x4", "length": 10.0, "species": "Southern Yellow Pine", "category": "TFP", "standard_pieces": 280},
            {"sku": "TFP-2X6-12", "size": "2x6", "length": 12.0, "species": "Southern Yellow Pine", "category": "TFP", "standard_pieces": 200},
            {"sku": "RAW-4X4-8", "size": "4x4", "length": 8.0, "species": "Douglas Fir", "category": "RAW", "standard_pieces": 300},
            {"sku": "TREATED-2X4-10", "size": "2x4", "length": 10.0, "species": "Hem-Fir", "category": "TREATED", "standard_pieces": 250}
        ]
        
        for item_data in items_data:
            existing = ItemMaster.query.filter_by(sku=item_data['sku']).first()
            if not existing:
                item = ItemMaster(**item_data)
                db.session.add(item)
                print(f"  Created item master: {item_data['sku']}")
            else:
                print(f"  Item master already exists: {item_data['sku']}")
        
        db.session.commit()
        
        print("\nSeeding bundles...")
        item_tfp = ItemMaster.query.filter_by(sku="TFP-4X4-10").first()
        item_raw = ItemMaster.query.filter_by(sku="RAW-4X4-8").first()
        admin_user = User.query.filter_by(email="admin@test.com").first()
        
        bundles_data = [
            {"lot_id": "GRP001", "item_master_id": item_tfp.id if item_tfp else None, "owned_by": "GRP", "location": "GRP_SEBREE", "status": "TREATED", "real_pieces": 280},
            {"lot_id": "GRP002", "item_master_id": item_tfp.id if item_tfp else None, "owned_by": "GRP", "location": "LCP", "status": "TREATED", "real_pieces": 200},
            {"lot_id": "GRP003", "item_master_id": item_raw.id if item_raw else None, "owned_by": "GRP", "location": "GRP_MAIN", "status": "RAW", "real_pieces": 300},
            {"lot_id": "GRP004", "item_master_id": item_tfp.id if item_tfp else None, "owned_by": "GRP", "location": "GRP_SEBREE", "status": "TFP", "real_pieces": 250},
            {"lot_id": "GRP005", "item_master_id": item_raw.id if item_raw else None, "owned_by": "GRP", "location": "LCP", "status": "RAW", "real_pieces": 180},
            {"lot_id": "LCP001", "item_master_id": item_tfp.id if item_tfp else None, "owned_by": "LCP", "location": "LCP", "status": "TREATED", "real_pieces": 220},
            {"lot_id": "LCP002", "item_master_id": item_raw.id if item_raw else None, "owned_by": "LCP", "location": "GRP_SEBREE", "status": "RAW", "real_pieces": 150},
            {"lot_id": "GRP006", "item_master_id": item_tfp.id if item_tfp else None, "owned_by": "GRP", "location": "CUSTOMER_A", "status": "FINISHED", "real_pieces": 275}
        ]
        
        for bundle_data in bundles_data:
            existing = Bundle.query.filter_by(lot_id=bundle_data['lot_id']).first()
            if not existing:
                bundle = Bundle(
                    **bundle_data,
                    transformation_history=[{
                        'action': 'SEEDED',
                        'timestamp': datetime.utcnow().isoformat(),
                        'note': 'Initial seed data'
                    }],
                    created_by=admin_user.id if admin_user else None
                )
                db.session.add(bundle)
                print(f"  Created bundle: {bundle_data['lot_id']} (owner: {bundle_data['owned_by']}, location: {bundle_data['location']})")
            else:
                print(f"  Bundle already exists: {bundle_data['lot_id']}")
        
        db.session.commit()
        
        print("\nSeeding process flows...")
        flows_data = [
            {"from_lot_id": "GRP001", "to_lot_id": "GRP001", "type": "TREAT", "pieces_in": 280, "pieces_out": 280},
            {"from_lot_id": "GRP004", "to_lot_id": "GRP004", "type": "BW_TAP", "pieces_in": 250, "pieces_out": 250},
            {"from_lot_id": "GRP002", "to_lot_id": "GRP002", "type": "TRANSFER", "pieces_in": 200, "pieces_out": 200, "notes": "Transferred to LCP"}
        ]
        
        for flow_data in flows_data:
            existing = ProcessFlow.query.filter_by(
                from_lot_id=flow_data['from_lot_id'],
                type=flow_data['type']
            ).first()
            if not existing:
                flow = ProcessFlow(
                    **flow_data,
                    created_by=admin_user.id if admin_user else None
                )
                db.session.add(flow)
                print(f"  Created process flow: {flow_data['from_lot_id']} -> {flow_data['type']}")
            else:
                print(f"  Process flow already exists: {flow_data['from_lot_id']} {flow_data['type']}")
        
        db.session.commit()
        
        print("\n" + "="*50)
        print("Seed data created successfully!")
        print("="*50)
        print("\nTest credentials:")
        print("  Admin:    admin@test.com / admin123")
        print("  Office:   office@test.com / office123")
        print("  Operator: operator@test.com / op123")
        print("  Yardman:  yardman@test.com / yard123")
        print("  Client:   client@test.com / client123")
        print("\nThird-party test bundles:")
        print("  GRP002: owned by GRP, located at LCP (third-party scenario)")
        print("  LCP002: owned by LCP, located at GRP_SEBREE (third-party scenario)")
        print("="*50)


if __name__ == '__main__':
    seed_database()
