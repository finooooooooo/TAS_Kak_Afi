import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, send_file
from werkzeug.utils import secure_filename
from blueprints.auth import admin_required
from db import get_db_connection, get_db_cursor
import services
import openpyxl
from io import BytesIO

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    # Fetch stats
    sales_data = services.get_sales_report_last_7_days()
    top_products = services.get_top_products()

    # Format for Chart.js
    chart_dates = [r['date'] for r in sales_data]
    chart_sales = [int(r['total']) for r in sales_data] # Ensure int

    top_names = [r['name'] for r in top_products]
    top_counts = [int(r['sold']) for r in top_products]

    return render_template('admin/dashboard.html',
                           chart_dates=chart_dates,
                           chart_sales=chart_sales,
                           top_names=top_names,
                           top_counts=top_counts)

@admin_bp.route('/products', methods=('GET', 'POST'))
@admin_required
def products():
    conn = get_db_connection()
    cur = get_db_cursor(conn)

    if request.method == 'POST':
        name = request.form['name']
        price = request.form['price']
        category = request.form['category']
        stock = request.form['stock']
        is_managed = 'is_inventory_managed' in request.form

        image_url = 'https://placehold.co/600x400?text=No+Image' # Default

        # Handle Image Upload
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                upload_folder = os.path.join(current_app.static_folder, 'uploads')

                # Ensure directory exists (Anti-Bug: Missing Files)
                if not os.path.exists(upload_folder):
                    os.makedirs(upload_folder)

                filepath = os.path.join(upload_folder, filename)
                file.save(filepath)
                # Store relative path for frontend
                image_url = url_for('static', filename=f'uploads/{filename}')

        try:
            cur.execute(
                """
                INSERT INTO products (name, price, category, image_url, is_inventory_managed, stock)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (name, price, category, image_url, is_managed, stock)
            )
            conn.commit()
            flash('Product added successfully.')
        except Exception as e:
            conn.rollback()
            flash(f'Error adding product: {e}')
        finally:
            cur.close()
            conn.close()

        return redirect(url_for('admin.products'))

    # GET: List products
    cur.execute("SELECT * FROM products ORDER BY id DESC")
    products_list = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('admin/products.html', products=products_list)

@admin_bp.route('/reports')
@admin_required
def reports():
    conn = get_db_connection()
    cur = get_db_cursor(conn)
    cur.execute("SELECT * FROM orders ORDER BY created_at DESC")
    orders = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin/reports.html', orders=orders)

@admin_bp.route('/reports/export')
@admin_required
def export_reports():
    conn = get_db_connection()
    cur = get_db_cursor(conn)
    cur.execute("SELECT * FROM orders ORDER BY created_at DESC")
    orders = cur.fetchall()
    cur.close()
    conn.close()

    # Create Excel
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sales Report"

    headers = ['ID', 'Transaction Code', 'Date', 'Payment Method', 'Subtotal', 'Tax', 'Total', 'Status']
    ws.append(headers)

    for o in orders:
        # Calculate Subtotal (Total - Tax)
        subtotal = o['total_amount'] - o['tax_amount']
        ws.append([
            o['id'],
            o['transaction_code'],
            o['created_at'],
            o['payment_method'],
            subtotal,
            o['tax_amount'],
            o['total_amount'],
            o['status']
        ])

    out = BytesIO()
    wb.save(out)
    out.seek(0)

    return send_file(out, download_name='sales_report.xlsx', as_attachment=True)

@admin_bp.route('/transactions/void/<int:order_id>', methods=['POST'])
@admin_required
def void_order(order_id):
    try:
        services.void_transaction(order_id)
        flash('Transaction voided successfully.')
    except Exception as e:
        flash(f'Error voiding transaction: {e}')
    return redirect(url_for('admin.reports'))
