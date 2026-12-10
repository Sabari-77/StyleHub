// StyleHub - Real-Time Storefront & Cart Engine

function getWishlist() {
  try {
    return JSON.parse(localStorage.getItem('stylehub_wishlist') || '[]');
  } catch {
    return [];
  }
}

function toggleWishlist(productId, btn) {
  let list = getWishlist();
  const idx = list.indexOf(productId);
  if (idx > -1) {
    list.splice(idx, 1);
    btn.classList.remove('active');
    btn.innerHTML = '<i class="bi bi-heart"></i>';
  } else {
    list.push(productId);
    btn.classList.add('active');
    btn.innerHTML = '<i class="bi bi-heart-fill text-danger"></i>';
  }
  localStorage.setItem('stylehub_wishlist', JSON.stringify(list));
}

function initWishlistIcons() {
  const list = getWishlist();
  document.querySelectorAll('.wishlist-btn').forEach(btn => {
    const id = parseInt(btn.dataset.id, 10);
    if (list.includes(id)) {
      btn.classList.add('active');
      btn.innerHTML = '<i class="bi bi-heart-fill text-danger"></i>';
    }
  });
}

// Fetch & Render Live Server-Backed Shopping Cart
async function refreshCart() {
  try {
    const res = await fetch('/api/cart');
    const cart = await res.json();
    renderCart(cart);
  } catch (e) {
    console.error('Cart sync error:', e);
  }
}

function renderCart(cart) {
  document.querySelectorAll('.cart-badge').forEach(b => {
    b.textContent = cart.count || 0;
  });

  const body = document.getElementById('cartDrawerBody');
  const footer = document.getElementById('cartDrawerFooter');
  const shipBar = document.getElementById('freeShippingBar');
  const shipText = document.getElementById('freeShippingText');
  if (!body) return;

  if (shipBar && shipText) {
    const pct = Math.min(100, Math.round((cart.subtotal / 50) * 100));
    shipBar.style.width = `${pct}%`;
    if (cart.subtotal === 0) {
      shipText.textContent = 'Add $50.00+ for Free Express Delivery!';
    } else if (cart.free_shipping_left > 0) {
      shipText.textContent = `Add $${cart.free_shipping_left.toFixed(2)} more for Free Express Delivery!`;
    } else {
      shipText.innerHTML = '<span class="text-success fw-bold"><i class="bi bi-check-circle-fill me-1"></i>You unlocked Free Express Delivery!</span>';
    }
  }

  if (!cart.items || cart.items.length === 0) {
    body.innerHTML = `
      <div class="text-center py-5 text-muted">
        <i class="bi bi-bag-x display-3 opacity-50"></i>
        <p class="mt-3 mb-0">Your shopping bag is empty.</p>
      </div>
    `;
    if (footer) footer.classList.add('d-none');
    return;
  }

  if (footer) footer.classList.remove('d-none');

  body.innerHTML = cart.items.map(item => `
    <div class="d-flex gap-3 align-items-center border-bottom pb-3 mb-3">
      <img src="${item.image_url}" alt="${item.name}" style="width:64px;height:72px;object-fit:cover;border-radius:10px;">
      <div class="flex-grow-1">
        <div class="fw-bold small">${item.name}</div>
        <div class="text-muted" style="font-size:0.75rem;">Size: <strong>${item.size}</strong> &bull; $${item.price.toFixed(2)}</div>
        <div class="d-flex align-items-center gap-2 mt-2">
          <button class="btn btn-sm btn-outline-secondary py-0 px-2" onclick="updateCartQty(${item.product_id}, '${item.size}', -1)">-</button>
          <span class="fw-bold small">${item.quantity}</span>
          <button class="btn btn-sm btn-outline-secondary py-0 px-2" onclick="updateCartQty(${item.product_id}, '${item.size}', 1)">+</button>
          <button class="btn btn-sm btn-link text-danger ms-auto p-0" onclick="removeCartItem(${item.product_id}, '${item.size}')" title="Remove"><i class="bi bi-trash"></i></button>
        </div>
      </div>
    </div>
  `).join('');

  document.getElementById('cartSubtotal').textContent = `$${cart.subtotal.toFixed(2)}`;
  document.getElementById('cartShipping').textContent = cart.shipping === 0 ? 'FREE' : `$${cart.shipping.toFixed(2)}`;
  document.getElementById('cartTotal').textContent = `$${cart.total.toFixed(2)}`;
}

async function addToCart(productId, size = 'M', quantity = 1) {
  try {
    const res = await fetch('/api/cart/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product_id: productId, size, quantity })
    });
    const data = await res.json();
    if (data.success) {
      renderCart(data.cart);
      showAlert(data.message, 'success');
      const drawerEl = document.getElementById('cartOffcanvas');
      if (drawerEl) bootstrap.Offcanvas.getOrCreateInstance(drawerEl).show();
    } else {
      showAlert(data.message, 'warning');
    }
  } catch {
    showAlert('Could not add item to bag.', 'danger');
  }
}

async function updateCartQty(productId, size, delta) {
  const res = await fetch('/api/cart/update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ product_id: productId, size, delta })
  });
  const data = await res.json();
  if (data.success) renderCart(data.cart);
}

async function removeCartItem(productId, size) {
  const res = await fetch('/api/cart/remove', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ product_id: productId, size })
  });
  const data = await res.json();
  if (data.success) renderCart(data.cart);
}

async function submitCheckout(e) {
  e.preventDefault();
  const address = document.getElementById('checkoutAddress').value.trim();
  const payment_method = document.getElementById('checkoutPayment').value;

  const res = await fetch('/checkout', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ address, payment_method })
  });
  const data = await res.json();
  if (data.require_login) {
    window.location.href = '/login';
    return;
  }
  if (data.success) {
    renderCart(data.cart);
    const drawerEl = document.getElementById('cartOffcanvas');
    if (drawerEl) bootstrap.Offcanvas.getOrCreateInstance(drawerEl).hide();
    showOrderModal(data.items_summary, '');
  } else {
    showAlert(data.message, 'warning');
  }
}

function buyNow(productId, productName, price, size = 'M') {
  fetch(`/buy/${productId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ size, quantity: 1 })
  })
    .then(r => r.json())
    .then(data => {
      if (data.require_login) {
        window.location.href = '/login';
        return;
      }
      if (data.success) {
        showOrderModal(productName, `$${parseFloat(price).toFixed(2)}`);
      } else {
        showAlert(data.message, 'warning');
      }
    })
    .catch(() => showAlert('Something went wrong. Please try again.', 'danger'));
}

// Quick View Product Modal
function openQuickView(btn) {
  const d = btn.dataset;
  document.getElementById('qvImage').src = d.image;
  document.getElementById('qvCategory').textContent = d.category;
  document.getElementById('qvName').textContent = d.name;
  document.getElementById('qvPrice').textContent = `$${parseFloat(d.price).toFixed(2)}`;
  document.getElementById('qvDesc').textContent = d.desc;
  document.getElementById('qvStock').textContent = parseInt(d.stock, 10) > 0 ? `${d.stock} units in stock` : 'Out of Stock';

  const sizeSelect = document.getElementById('qvSize');
  sizeSelect.innerHTML = d.category === 'Accessories'
    ? '<option value="One Size">One Size</option>'
    : '<option value="S">S</option><option value="M" selected>M</option><option value="L">L</option><option value="XL">XL</option>';

  const addBtn = document.getElementById('qvAddBtn');
  addBtn.disabled = parseInt(d.stock, 10) <= 0;
  addBtn.onclick = () => {
    const qty = parseInt(document.getElementById('qvQty').value || '1', 10);
    bootstrap.Modal.getInstance(document.getElementById('quickViewModal')).hide();
    addToCart(parseInt(d.id, 10), sizeSelect.value, qty);
  };

  bootstrap.Modal.getOrCreateInstance(document.getElementById('quickViewModal')).show();
}

function showOrderModal(productName, price) {
  const overlay = document.getElementById('orderModal');
  if (overlay) {
    document.getElementById('modalProductName').textContent = productName;
    document.getElementById('modalPrice').textContent = price || 'Confirmed!';
    overlay.classList.add('show');
  }
}

function closeOrderModal() {
  const overlay = document.getElementById('orderModal');
  if (overlay) overlay.classList.remove('show');
}

function showAlert(msg, type) {
  const div = document.createElement('div');
  div.className = `alert alert-${type} alert-dismissible fade show position-fixed top-0 start-50 translate-middle-x mt-3 shadow`;
  div.style.zIndex = '9999';
  div.innerHTML = `${msg}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
  document.body.appendChild(div);
  setTimeout(() => div.remove(), 4000);
}

// Admin: populate edit modal safely using data-* attributes
function openEditProductModal(btn) {
  const d = btn.dataset;
  document.getElementById('edit_product_id').value = d.id;
  document.getElementById('edit_name').value = d.name;
  document.getElementById('edit_category').value = d.category;
  document.getElementById('edit_price').value = d.price;
  document.getElementById('edit_description').value = d.desc;
  document.getElementById('edit_image_url').value = d.image;
  document.getElementById('edit_stock').value = d.stock;
  bootstrap.Modal.getOrCreateInstance(document.getElementById('editProductModal')).show();
}

document.addEventListener('DOMContentLoaded', function () {
  refreshCart();
  initWishlistIcons();

  const checkoutForm = document.getElementById('checkoutForm');
  if (checkoutForm) checkoutForm.addEventListener('submit', submitCheckout);

  const overlay = document.getElementById('orderModal');
  if (overlay) {
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) closeOrderModal();
    });
  }

  setTimeout(() => {
    document.querySelectorAll('.alert-dismissible').forEach(a => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(a);
      if (bsAlert) bsAlert.close();
    });
  }, 4500);
});
