from flask import Blueprint, render_template, request, jsonify, session
from blueprints.auth import login_required
from db import get_db_connection, get_db_cursor
import services
import datetime

pos_bp = Blueprint('pos', __name__, url_prefix='/pos')

@pos_bp.route('/')
@login_required
def index():
    conn = get_db_connection()
    cur = get_db_cursor(conn)
    cur.execute("SELECT * FROM products WHERE stock > 0 OR is_inventory_managed = FALSE ORDER BY name")
    products = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('pos/index.html', products=products)

@pos_bp.route('/api/order', methods=['POST'])
@login_required
def create_order():
    data = request.get_json()
    items = data.get('items', [])
    payment_method = data.get('payment_method', 'cash')

    if not items:
        return jsonify({'error': 'No items in cart'}), 400

    transaction_code = f"TRX-{int(datetime.datetime.now().timestamp())}"

    try:
        order_id = services.create_order(transaction_code, items, payment_method)
        return jsonify({'success': True, 'order_id': order_id, 'transaction_code': transaction_code})
    except services.ServiceError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        # In production, log this error
        return jsonify({'error': 'Internal Server Error'}), 500
