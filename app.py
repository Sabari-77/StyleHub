import os
import io
import csv
import hashlib
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, send_file
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'stylehub_secret_2026_prod')

DATA_DIR = 'data'
try:
    os.makedirs(DATA_DIR, exist_ok=True)
    DB_PATH = os.path.join(DATA_DIR, 'stylehub.db')
except OSError:
    DB_PATH = os.path.join('/tmp', 'stylehub.db')


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn


def rows_to_dicts(rows):
    return [dict(r) for r in rows] if rows else []


def hash_legacy_sha256(password):
    return hashlib.sha256(password.encode()).hexdigest()


def verify_user_password(stored_hash, raw_password):
    if not stored_hash:
        return False
    if stored_hash.startswith(('scrypt:', 'pbkdf2:')):
        return check_password_hash(stored_hash, raw_password)
    return stored_hash == hash_legacy_sha256(raw_password)


def init_sqlite():
    conn = get_db()
    c = conn.cursor()
    c.execute("PRAGMA journal_mode=WAL;")

    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        description TEXT,
        stock INTEGER DEFAULT 0,
        image_url TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        user_name TEXT,
        user_email TEXT,
        product_id INTEGER,
        product_name TEXT,
        size TEXT DEFAULT 'M',
        quantity INTEGER DEFAULT 1,
        total_price REAL,
        shipping_address TEXT,
        payment_method TEXT DEFAULT 'Card',
        status TEXT DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        message TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS newsletter (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    );
    """)

    # Safe migrations for existing orders tables
    order_cols = {r[1] for r in c.execute("PRAGMA table_info(orders)").fetchall()}
    if 'size' not in order_cols:
        c.execute("ALTER TABLE orders ADD COLUMN size TEXT DEFAULT 'M'")
    if 'shipping_address' not in order_cols:
        c.execute("ALTER TABLE orders ADD COLUMN shipping_address TEXT")
    if 'payment_method' not in order_cols:
        c.execute("ALTER TABLE orders ADD COLUMN payment_method TEXT DEFAULT 'Card'")

    # Seed Admin account safely
    c.execute("INSERT OR IGNORE INTO admins (username, password) VALUES (?, ?)", ('admin', 'admin123'))

    # Seed Demo Shopper account safely
    c.execute(
        "INSERT OR IGNORE INTO users (name, email, password) VALUES (?, ?, ?)",
        ('Aarav Sharma', 'customer@stylehub.in', generate_password_hash('style123'))
    )

    # Seed 12 curated fashion products if catalog is empty
    if c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        sample = [
            ('Classic Oxford White Shirt', 'Men', 34.99, 'Tailored 100% combed cotton white shirt built for office & smart-casual wear.', 45, 'https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=600&auto=format&fit=crop&q=80'),
            ('Floral Summer Midi Dress', 'Women', 49.99, 'Lightweight breathable floral wrap dress ideal for warm weather outings.', 30, 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=600&auto=format&fit=crop&q=80'),
            ('Indigo Selvedge Denim Jacket', 'Men', 79.99, 'Structured heavyweight denim jacket with brushed metal hardware.', 22, 'https://images.unsplash.com/photo-1601333144130-8cbb312386b6?w=600&auto=format&fit=crop&q=80'),
            ('Slim Fit Dark Wash Jeans', 'Men', 59.99, 'Stretch-comfort selvedge denim jeans in timeless deep indigo.', 38, 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=600&auto=format&fit=crop&q=80'),
            ('Silk Blend Evening Gown', 'Women', 129.99, 'Flowing satin-draped evening gown crafted for formal occasions.', 14, 'https://images.unsplash.com/photo-1566479179817-0b3e8e7f05c0?w=600&auto=format&fit=crop&q=80'),
            ('Pique Knit Polo Tee', 'Men', 24.99, 'Soft breathable cotton pique polo with tailored collar rib.', 60, 'https://images.unsplash.com/photo-1625910513630-e1e4d2a2e75f?w=600&auto=format&fit=crop&q=80'),
            ('Kids Fleece Graphic Hoodie', 'Kids', 34.99, 'Cozy brushed-cotton pullover hoodie built for everyday comfort.', 35, 'https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?w=600&auto=format&fit=crop&q=80'),
            ('Pleated Striped Midi Skirt', 'Women', 39.99, 'High-waist pleated skirt with crisp tailoring for desk-to-dinner looks.', 24, 'https://images.unsplash.com/photo-1583496661160-fb5886a0aaaa?w=600&auto=format&fit=crop&q=80'),
            ('Athleisure Tapered Joggers', 'Men', 44.99, 'Moisture-wicking stretch track pants with zippered pockets.', 42, 'https://images.unsplash.com/photo-1606902965551-dce093cda6e7?w=600&auto=format&fit=crop&q=80'),
            ('Kids Festive Cotton Dress', 'Kids', 44.99, 'Soft woven cotton dress with delicate bow detailing.', 18, 'https://images.unsplash.com/photo-1518831959646-742c3a14ebf7?w=600&auto=format&fit=crop&q=80'),
            ('Full-Grain Leather Belt', 'Accessories', 22.99, 'Hand-finished vegetable-tanned leather belt with matte brass buckle.', 75, 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=600&auto=format&fit=crop&q=80'),
            ('Cashmere Blend Winter Scarf', 'Accessories', 26.99, 'Ultra-soft woven scarf with classic fringe finish.', 50, 'https://images.unsplash.com/photo-1601924994987-69e26d50dc26?w=600&auto=format&fit=crop&q=80'),
        ]
        c.executemany(
            "INSERT INTO products (name, category, price, description, stock, image_url) VALUES (?,?,?,?,?,?)",
            sample
        )

    # Seed starter orders for analytics demo if empty
    demo_user = c.execute("SELECT id, name, email FROM users WHERE email = ?", ('customer@stylehub.in',)).fetchone()
    if demo_user and c.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
        starter_orders = [
            (demo_user[0], demo_user[1], demo_user[2], 3, 'Indigo Selvedge Denim Jacket', 'L', 1, 79.99, 'RS Puram, Coimbatore, TN', 'UPI', 'Delivered'),
            (demo_user[0], demo_user[1], demo_user[2], 2, 'Floral Summer Midi Dress', 'M', 1, 49.99, 'RS Puram, Coimbatore, TN', 'Card', 'Shipped'),
            (demo_user[0], demo_user[1], demo_user[2], 1, 'Classic Oxford White Shirt', 'M', 2, 69.98, 'RS Puram, Coimbatore, TN', 'Card', 'Confirmed'),
        ]
        c.executemany(
            '''INSERT INTO orders
               (user_id, user_name, user_email, product_id, product_name, size, quantity, total_price, shipping_address, payment_method, status)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
            starter_orders
        )

    conn.commit()
    conn.close()


def setup():
    init_sqlite()


# Run safely at import (works cleanly under gunicorn --preload)
setup()


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return wrapper


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please sign in to continue.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


def query(sql, params=(), fetchone=False, commit=False):
    conn = get_db()
    c = conn.cursor()
    c.execute(sql, params)
    if commit:
        conn.commit()
        last_id = c.lastrowid
        conn.close()
        return last_id
    result = c.fetchone() if fetchone else c.fetchall()
    conn.close()
    if fetchone:
        return dict(result) if result else None
    return rows_to_dicts(result)


@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'db_ready': os.path.exists(DB_PATH)}), 200


@app.route('/')
def index():
    search = request.args.get('search', '').strip()
    category = request.args.get('category', '').strip()
    sort = request.args.get('sort', 'featured').strip()

    order_clause = "ORDER BY id ASC"
    if sort == 'price_asc':
        order_clause = "ORDER BY price ASC"
    elif sort == 'price_desc':
        order_clause = "ORDER BY price DESC"
    elif sort == 'newest':
        order_clause = "ORDER BY id DESC"

    where_parts = []
    params = []
    if search:
        where_parts.append("(name LIKE ? OR description LIKE ? OR category LIKE ?)")
        params.extend([f'%{search}%', f'%{search}%', f'%{search}%'])
    if category:
        where_parts.append("category = ?")
        params.append(category)
    if sort == 'in_stock':
        where_parts.append("stock > 0")

    where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""
    products = query(f"SELECT * FROM products {where_sql} {order_clause}", tuple(params))

    cart = session.get('cart', [])
    cart_count = sum(item.get('quantity', 1) for item in cart)

    return render_template(
        'index.html',
        products=products,
        search=search,
        category=category,
        sort=sort,
        cart_count=cart_count
    )


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        email = (request.form.get('email') or '').strip().lower()
        raw_pw = request.form.get('password') or ''

        if not name or not email or len(raw_pw) < 6:
            flash('Please provide a valid name, email, and password (min 6 characters).', 'danger')
            return render_template('register.html')

        password = generate_password_hash(raw_pw)
        try:
            query("INSERT INTO users (name, email, password) VALUES (?,?,?)", (name, email, password), commit=True)
            flash('Registration successful! Please sign in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already registered.', 'danger')
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip().lower()
        raw_pw = request.form.get('password') or ''
        user = query("SELECT * FROM users WHERE LOWER(email)=?", (email,), fetchone=True)
        if user and verify_user_password(user['password'], raw_pw):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            flash(f"Welcome back, {user['name']}!", 'success')
            return redirect(url_for('index'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('user_email', None)
    session.pop('cart', None)
    flash('You have logged out.', 'info')
    return redirect(url_for('index'))


# ==============================================================================
# REAL SHOPPING CART, CHECKOUT & ORDER TRACKING
# ==============================================================================
def _build_cart_summary():
    cart = session.get('cart', [])
    subtotal = round(sum(float(i['price']) * int(i['quantity']) for i in cart), 2)
    shipping = 0.0 if (subtotal == 0 or subtotal >= 50.0) else 6.99
    total = round(subtotal + shipping, 2)
    count = sum(int(i['quantity']) for i in cart)
    free_shipping_left = max(0.0, round(50.0 - subtotal, 2))
    return {
        'items': cart,
        'count': count,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': total,
        'free_shipping_left': free_shipping_left
    }


@app.route('/api/cart', methods=['GET'])
def api_get_cart():
    return jsonify(_build_cart_summary())


@app.route('/api/cart/add', methods=['POST'])
def api_cart_add():
    payload = request.get_json(silent=True) or {}
    product_id = int(payload.get('product_id', 0))
    size = (payload.get('size') or 'M').strip()
    qty = max(1, min(int(payload.get('quantity', 1)), 10))

    product = query("SELECT * FROM products WHERE id=?", (product_id,), fetchone=True)
    if not product:
        return jsonify({'success': False, 'message': 'Product not found.'}), 404
    if product['stock'] < qty:
        return jsonify({'success': False, 'message': f"Only {product['stock']} units left in stock."}), 400

    cart = session.get('cart', [])
    found = False
    for item in cart:
        if item['product_id'] == product_id and item['size'] == size:
            new_qty = item['quantity'] + qty
            if new_qty > product['stock']:
                return jsonify({'success': False, 'message': f"Cannot exceed available stock ({product['stock']})."}), 400
            item['quantity'] = new_qty
            found = True
            break

    if not found:
        cart.append({
            'product_id': product['id'],
            'name': product['name'],
            'category': product['category'],
            'price': float(product['price']),
            'image_url': product['image_url'],
            'size': size,
            'quantity': qty
        })

    session['cart'] = cart
    session.modified = True
    summary = _build_cart_summary()
    return jsonify({'success': True, 'message': f"Added {product['name']} ({size}) to your bag.", 'cart': summary})


@app.route('/api/cart/update', methods=['POST'])
def api_cart_update():
    payload = request.get_json(silent=True) or {}
    product_id = int(payload.get('product_id', 0))
    size = (payload.get('size') or 'M').strip()
    delta = int(payload.get('delta', 0))

    cart = session.get('cart', [])
    updated = []
    for item in cart:
        if item['product_id'] == product_id and item['size'] == size:
            new_qty = item['quantity'] + delta
            if new_qty > 0:
                prod = query("SELECT stock FROM products WHERE id=?", (product_id,), fetchone=True)
                if prod and new_qty <= prod['stock']:
                    item['quantity'] = new_qty
                updated.append(item)
        else:
            updated.append(item)

    session['cart'] = updated
    session.modified = True
    return jsonify({'success': True, 'cart': _build_cart_summary()})


@app.route('/api/cart/remove', methods=['POST'])
def api_cart_remove():
    payload = request.get_json(silent=True) or {}
    product_id = int(payload.get('product_id', 0))
    size = (payload.get('size') or 'M').strip()

    cart = [i for i in session.get('cart', []) if not (i['product_id'] == product_id and i['size'] == size)]
    session['cart'] = cart
    session.modified = True
    return jsonify({'success': True, 'cart': _build_cart_summary()})


@app.route('/checkout', methods=['POST'])
def checkout():
    if 'user_id' not in session:
        return jsonify({'success': False, 'require_login': True, 'message': 'Please sign in to complete checkout.'})

    cart = session.get('cart', [])
    if not cart:
        return jsonify({'success': False, 'message': 'Your shopping bag is empty.'})

    payload = request.get_json(silent=True) or {}
    address = (payload.get('address') or 'Standard Delivery Address').strip()
    payment = (payload.get('payment_method') or 'Card').strip()

    conn = get_db()
    c = conn.cursor()
    placed_names = []
    try:
        for item in cart:
            prod = c.execute("SELECT id, name, price, stock FROM products WHERE id=?", (item['product_id'],)).fetchone()
            if not prod or prod['stock'] < item['quantity']:
                conn.rollback()
                conn.close()
                return jsonify({'success': False, 'message': f"Insufficient stock for {item['name']}."})

            line_total = round(float(prod['price']) * int(item['quantity']), 2)
            c.execute(
                '''INSERT INTO orders
                   (user_id, user_name, user_email, product_id, product_name, size, quantity, total_price, shipping_address, payment_method, status)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                (session['user_id'], session['user_name'], session.get('user_email', ''),
                 prod['id'], prod['name'], item['size'], item['quantity'], line_total, address, payment, 'Confirmed')
            )
            c.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (item['quantity'], prod['id']))
            placed_names.append(f"{prod['name']} x{item['quantity']}")

        conn.commit()
    finally:
        conn.close()

    session['cart'] = []
    session.modified = True
    return jsonify({
        'success': True,
        'message': 'Order confirmed!',
        'items_summary': ', '.join(placed_names),
        'cart': _build_cart_summary()
    })


@app.route('/buy/<int:product_id>', methods=['POST'])
def buy(product_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'require_login': True, 'message': 'Please sign in to place an order.'})

    payload = request.get_json(silent=True) or {}
    size = payload.get('size', 'M')
    qty = max(1, int(payload.get('quantity', 1)))

    conn = get_db()
    c = conn.cursor()
    product = c.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if not product:
        conn.close()
        return jsonify({'success': False, 'message': 'Product not found.'}), 404
    if product['stock'] < qty:
        conn.close()
        return jsonify({'success': False, 'message': f"Out of stock ({product['stock']} available)."}), 400

    total = round(float(product['price']) * qty, 2)
    c.execute(
        '''INSERT INTO orders (user_id, user_name, user_email, product_id, product_name, size, quantity, total_price, status)
           VALUES (?,?,?,?,?,?,?,?,?)''',
        (session['user_id'], session['user_name'], session.get('user_email', ''),
         product_id, product['name'], size, qty, total, 'Confirmed')
    )
    c.execute("UPDATE products SET stock = stock - ? WHERE id=?", (qty, product_id))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': f"Order placed for {product['name']} ({size})!", 'price': total})


@app.route('/orders')
@login_required
def customer_orders():
    orders = query(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC",
        (session['user_id'],)
    )
    return render_template('orders.html', orders=orders)


@app.route('/contact', methods=['POST'])
def contact():
    query(
        "INSERT INTO contacts (name, email, message) VALUES (?,?,?)",
        (request.form.get('name'), request.form.get('email'), request.form.get('message')),
        commit=True
    )
    flash('Your message has been sent! Our concierge team will respond within 24 hours.', 'success')
    return redirect(url_for('index') + '#contact')


@app.route('/newsletter', methods=['POST'])
def newsletter():
    try:
        query("INSERT INTO newsletter (email) VALUES (?)", ((request.form.get('email') or '').strip().lower(),), commit=True)
        flash('Subscribed to StyleHub updates!', 'success')
    except Exception:
        flash('You are already subscribed.', 'info')
    return redirect(url_for('index') + '#newsletter')


# ==============================================================================
# ADMIN CONSOLE (REAL-TIME ANALYTICS, INVENTORY, ORDERS & MESSAGES)
# ==============================================================================
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin'):
        return redirect(url_for('admin_dashboard'))
    if request.method == 'POST':
        admin = query(
            "SELECT * FROM admins WHERE username=? AND password=?",
            (request.form.get('username'), request.form.get('password')),
            fetchone=True
        )
        if admin:
            session['admin'] = True
            session['admin_name'] = admin['username']
            return redirect(url_for('admin_dashboard'))
        flash('Invalid admin credentials.', 'danger')
    return render_template('admin_login.html')


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    session.pop('admin_name', None)
    return redirect(url_for('admin_login'))


@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    total_users = query("SELECT COUNT(*) as cnt FROM users", fetchone=True)['cnt']
    total_orders = query("SELECT COUNT(*) as cnt FROM orders", fetchone=True)['cnt']
    total_products = query("SELECT COUNT(*) as cnt FROM products", fetchone=True)['cnt']
    rev_row = query("SELECT COALESCE(SUM(total_price), 0) as rev FROM orders WHERE status != 'Cancelled'", fetchone=True)
    total_revenue = float(rev_row['rev'] or 0)
    recent_orders = query("SELECT * FROM orders ORDER BY created_at DESC LIMIT 8")
    low_stock_count = query("SELECT COUNT(*) as cnt FROM products WHERE stock <= 15", fetchone=True)['cnt']

    status_stats = query("SELECT status, COUNT(*) as count FROM orders GROUP BY status")
    category_sales = query(
        '''SELECT p.category, COALESCE(SUM(o.total_price), 0) as revenue
           FROM products p LEFT JOIN orders o ON p.id = o.product_id AND o.status != 'Cancelled'
           GROUP BY p.category'''
    )

    return render_template(
        'admin_dashboard.html',
        total_users=total_users,
        total_orders=total_orders,
        total_products=total_products,
        total_revenue=total_revenue,
        low_stock_count=low_stock_count,
        recent_orders=recent_orders,
        status_stats=status_stats,
        category_sales=category_sales,
        show_users=False
    )


@app.route('/admin/products', methods=['GET', 'POST'])
@admin_required
def admin_products():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            query(
                "INSERT INTO products (name, category, price, description, image_url, stock) VALUES (?,?,?,?,?,?)",
                (request.form['name'], request.form['category'], float(request.form['price']),
                 request.form.get('description', ''), request.form.get('image_url', ''), int(request.form['stock'])),
                commit=True
            )
            flash('Product added to catalog!', 'success')
        elif action == 'delete':
            query("DELETE FROM products WHERE id=?", (int(request.form['product_id']),), commit=True)
            flash('Product deleted.', 'info')
        elif action == 'edit':
            query(
                "UPDATE products SET name=?, category=?, price=?, description=?, image_url=?, stock=? WHERE id=?",
                (request.form['name'], request.form['category'], float(request.form['price']),
                 request.form.get('description', ''), request.form.get('image_url', ''),
                 int(request.form['stock']), int(request.form['product_id'])),
                commit=True
            )
            flash('Product updated!', 'success')
        return redirect(url_for('admin_products'))

    products = query("SELECT * FROM products ORDER BY id DESC")
    return render_template('admin_products.html', products=products)


@app.route('/admin/orders', methods=['GET', 'POST'])
@admin_required
def admin_orders():
    if request.method == 'POST':
        query(
            "UPDATE orders SET status=? WHERE id=?",
            (request.form['status'], int(request.form['order_id'])),
            commit=True
        )
        flash(f"Order #{request.form['order_id']} status updated to {request.form['status']}.", 'success')
        return redirect(url_for('admin_orders'))

    orders = query("SELECT * FROM orders ORDER BY created_at DESC")
    return render_template('admin_orders.html', orders=orders)


@app.route('/admin/orders/export')
@admin_required
def admin_export_orders():
    orders = query("SELECT * FROM orders ORDER BY created_at DESC")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(['Order ID', 'Customer', 'Email', 'Product', 'Size', 'Qty', 'Total ($)', 'Payment', 'Status', 'Date'])
    for o in orders:
        writer.writerow([
            o['id'], o['user_name'], o['user_email'], o['product_name'],
            o.get('size', 'M'), o['quantity'], o['total_price'],
            o.get('payment_method', 'Card'), o['status'], o['created_at']
        ])
    out.seek(0)
    return send_file(
        io.BytesIO(out.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'stylehub_orders_{datetime.now().strftime("%Y%m%d")}.csv'
    )


@app.route('/admin/users')
@admin_required
def admin_users():
    users = query(
        '''SELECT u.id, u.name, u.email, u.created_at, COUNT(o.id) as order_count
           FROM users u LEFT JOIN orders o ON u.id = o.user_id
           GROUP BY u.id ORDER BY u.created_at DESC'''
    )
    return render_template(
        'admin_dashboard.html',
        users=users,
        show_users=True,
        total_users=len(users),
        total_orders=0,
        total_products=0,
        total_revenue=0,
        low_stock_count=0,
        recent_orders=[],
        status_stats=[],
        category_sales=[]
    )


@app.route('/admin/messages')
@admin_required
def admin_messages():
    contacts = query("SELECT * FROM contacts ORDER BY created_at DESC")
    subscribers = query("SELECT * FROM newsletter ORDER BY created_at DESC")
    return render_template('admin_messages.html', contacts=contacts, subscribers=subscribers)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
