# GRP Inventory Backend API

## Overview
Complete Flask backend for GRP Inventory Management System (SRS v3.0). Optimized for VPS with 4GB RAM/2vCPU supporting 50 concurrent users.

## Stack
- **Python 3.11** + Flask 3.0 + SQLAlchemy 2.0
- **Flask-JWT-Extended** for authentication (24h tokens)
- **PostgreSQL 15** for database
- **Gunicorn** (4 workers + 2 threads) for production
- **pandas + openpyxl** for Excel reports
- **reportlab** for PDF reports
- **qrcode** for label generation

## Project Structure
```
grp-inventory-backend/
├── app.py                 # Flask app principal
├── models.py              # 10 SQLAlchemy models
├── middleware.py          # JWT + RBAC decorators
├── config.py              # Configuration (dev/prod)
├── routes/
│   ├── auth.py            # Authentication endpoints
│   ├── bundles.py         # Bundle CRUD + split/merge
│   ├── sales.py           # Sales orders + credits
│   ├── transformations.py # Process flows
│   └── reports.py         # Reports + dashboard
├── utils/
│   ├── validators.py      # Input validation
│   └── reports.py         # Excel/PDF generation
├── seed.py                # Test data seeder
├── gunicorn.conf.py       # Production config
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Database Models (10 tables)
1. **users** - RBAC (ADMIN, OFFICE, OPERATOR, YARDMAN, CLIENT)
2. **bundles** - Core inventory with lot_id, owned_by, location
3. **item_masters** - Product catalog
4. **process_flows** - Transformation tracking
5. **sales_orders** - Sales with third-party detection
6. **internal_credits** - Auto-generated credits
7. **locations** - Warehouses/facilities
8. **audit_log** - Activity tracking
9. **loose_pieces** - Individual piece tracking
10. **label_reprints** - Reprint history
11. **manifests** - Shipment tracking

## API Endpoints (20+)

### Authentication
- `POST /api/auth/register` - Create user (admin only)
- `POST /api/auth/login` - Get JWT token
- `GET /api/auth/me` - Current user info

### Bundles
- `GET /api/bundles` - List with filters
- `POST /api/bundles` - Create bundle
- `GET /api/bundles/<lot_id>` - Get with history
- `PUT /api/bundles/<lot_id>` - Update bundle
- `PUT /api/bundles/<lot_id>/transfer` - Change location
- `POST /api/bundles/<lot_id>/split` - Split bundle
- `POST /api/bundles/merge` - Merge bundles

### Transformations
- `GET /api/transformations` - List all
- `POST /api/transformations` - Create (TREAT, BW_TAP, BW_PAT)

### Sales & Credits
- `GET /api/sales-orders` - List orders
- `POST /api/sales-orders` - Create (auto-detects third-party)
- `GET /api/sales-orders/<id>` - Order details
- `POST /api/sales-orders/<id>/approve` - Approve & generate credits
- `GET /api/internal-credits` - List credits

### Reports
- `GET /api/reports/sales` - Sales report (JSON/Excel/PDF)
- `GET /api/reports/credits` - Credits report
- `GET /api/reports/inventory` - Inventory report
- `GET /api/reports/bundle/<lot_id>/trace` - Full traceability

### Other
- `GET /api/locations` - List locations
- `GET /api/stats/dashboard` - Dashboard stats
- `POST /api/labels/<lot_id>/reprint` - Reprint label (admin)

## Key Features

### Third-Party Sales Detection
When `bundle.owned_by != bundle.location`, sales automatically:
- Set `is_third_party = True`
- Set `requires_approval = True`
- On approval, auto-generate `InternalCredit`

### Transformation Sequence Validation
- TREAT: Only RAW bundles
- BW_TAP: RAW or TREATED
- BW_PAT: TREATED or TFP only

### Split/Merge with Balance Validation
- Split: `sum(pieces_out) == pieces_in`
- Merge: Same owner, location, status

## Test Credentials
```
Admin:    admin@test.com / admin123
Office:   office@test.com / office123
Operator: operator@test.com / op123
Yardman:  yardman@test.com / yard123
Client:   client@test.com / client123
```

## Running Locally
```bash
# Install dependencies
pip install -r requirements.txt

# Seed database
python seed.py

# Run development server
python app.py

# Production (Gunicorn)
gunicorn -c gunicorn.conf.py app:app
```

## Docker Deployment
```bash
docker-compose up -d
```

## Environment Variables
- `DATABASE_URL` - PostgreSQL connection
- `SESSION_SECRET` - JWT secret key
- `REDIS_URL` - Redis connection (optional)
- `CORS_ORIGINS` - Allowed origins

## Recent Changes
- Initial implementation (Dec 2025)
- 10 SQLAlchemy models
- 20+ JWT-protected endpoints
- Excel/PDF report generation
- Third-party sales with auto-credits
- Docker compose for VPS deployment
