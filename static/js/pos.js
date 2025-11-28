// POS Logic
let cart = [];
const TAX_RATE = 0.10;

// On Load
document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('trx-date').innerText = new Date().toLocaleDateString('en-ID', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });

    // Search Filter
    document.getElementById('searchProduct').addEventListener('keyup', function() {
        let filter = this.value.toLowerCase();
        let nodes = document.getElementById('productGrid').children;
        for(let i=0; i<nodes.length; i++) {
            let name = nodes[i].querySelector('h4').innerText.toLowerCase();
            if(name.includes(filter)) {
                nodes[i].style.display = "block";
            } else {
                nodes[i].style.display = "none";
            }
        }
    });

    // Cash Change Calc
    document.getElementById('cashReceived').addEventListener('keyup', function() {
        let cash = parseInt(this.value) || 0;
        let total = calculateTotal().total;
        let change = cash - total;
        document.getElementById('changeAmount').innerText = "Rp " + (change < 0 ? 0 : change).toLocaleString('id-ID');
    });
});

function addToCart(id, name, price, stock, isManaged, img) {
    // Check existing
    let existingItem = cart.find(i => i.id === id);

    if(existingItem) {
        if(isManaged && existingItem.qty >= stock) {
            showToast(`Out of Stock! Only ${stock} available.`, true);
            return;
        }
        existingItem.qty++;
    } else {
        if(isManaged && stock <= 0) {
            showToast(`Out of Stock!`, true);
            return;
        }
        cart.push({ id, name, price, qty: 1, stock, isManaged, img });
    }
    renderCart();
}

function removeFromCart(id) {
    cart = cart.filter(i => i.id !== id);
    renderCart();
}

function updateQty(id, change) {
    let item = cart.find(i => i.id === id);
    if(!item) return;

    let newQty = item.qty + change;

    if(newQty <= 0) {
        removeFromCart(id);
        return;
    }

    if(item.isManaged && newQty > item.stock) {
        showToast(`Cannot add more. Max stock: ${item.stock}`, true);
        return;
    }

    item.qty = newQty;
    renderCart();
}

function calculateTotal() {
    let subtotal = cart.reduce((sum, item) => sum + (item.price * item.qty), 0);
    // Integer Math as per backend logic
    let tax = Math.round(subtotal * TAX_RATE);
    let total = subtotal + tax;
    return { subtotal, tax, total };
}

function renderCart() {
    const container = document.getElementById('cartContainer');
    const emptyMsg = document.getElementById('emptyCart');

    // Reset Badges
    document.querySelectorAll('[id^="badge-"]').forEach(el => el.classList.add('hidden'));

    if(cart.length === 0) {
        container.innerHTML = '';
        container.appendChild(emptyMsg);
        emptyMsg.style.display = 'block';
    } else {
        emptyMsg.style.display = 'none';
        container.innerHTML = '';

        cart.forEach(item => {
            // Update Badge
            let badge = document.getElementById(`badge-${item.id}`);
            if(badge) {
                badge.innerText = item.qty;
                badge.classList.remove('hidden');
            }

            let div = document.createElement('div');
            div.className = 'flex justify-between items-center mb-4 p-2 bg-slate-50 rounded shadow-sm';
            div.innerHTML = `
                <div class="flex items-center gap-2">
                    <img src="${item.img}" class="w-10 h-10 object-cover rounded">
                    <div>
                        <div class="font-bold text-sm text-gray-800">${item.name}</div>
                        <div class="text-xs text-gray-500">@ Rp ${item.price}</div>
                    </div>
                </div>
                <div class="flex items-center gap-2">
                    <button onclick="updateQty(${item.id}, -1)" class="w-6 h-6 bg-red-100 text-red-600 rounded hover:bg-red-200 font-bold">-</button>
                    <span class="w-4 text-center text-sm font-bold">${item.qty}</span>
                    <button onclick="updateQty(${item.id}, 1)" class="w-6 h-6 bg-green-100 text-green-600 rounded hover:bg-green-200 font-bold">+</button>
                </div>
            `;
            container.appendChild(div);
        });
    }

    const { subtotal, tax, total } = calculateTotal();

    // Helper to format IDR
    const fmt = (n) => "Rp " + n.toLocaleString('id-ID');

    document.getElementById('cartSubtotal').innerText = fmt(subtotal);
    document.getElementById('cartTax').innerText = fmt(tax);
    document.getElementById('cartTotal').innerText = fmt(total);
}

function openPaymentModal() {
    if(cart.length === 0) {
        showToast('Cart is empty!', true);
        return;
    }

    const { subtotal, tax, total } = calculateTotal();
    const fmt = (n) => "Rp " + n.toLocaleString('id-ID');

    document.getElementById('paySubtotal').innerText = fmt(subtotal);
    document.getElementById('payTax').innerText = fmt(tax);
    document.getElementById('payTotal').innerText = fmt(total);

    // Reset View
    document.querySelector('input[name="paymentMethod"][value="cash"]').checked = true;
    togglePaymentView();
    document.getElementById('cashReceived').value = '';
    document.getElementById('changeAmount').innerText = 'Rp 0';

    document.getElementById('paymentModal').classList.remove('hidden');
}

function closePaymentModal() {
    document.getElementById('paymentModal').classList.add('hidden');
}

function togglePaymentView() {
    const method = document.querySelector('input[name="paymentMethod"]:checked').value;
    const cashView = document.getElementById('cashView');
    const qrisView = document.getElementById('qrisView');

    if (method === 'cash') {
        cashView.classList.remove('hidden');
        qrisView.classList.add('hidden');
    } else {
        cashView.classList.add('hidden');
        qrisView.classList.remove('hidden');
    }
}

async function submitOrder() {
    const method = document.querySelector('input[name="paymentMethod"]:checked').value;
    const { total } = calculateTotal();

    if (method === 'cash') {
        const cash = parseInt(document.getElementById('cashReceived').value) || 0;
        if (cash < total) {
            showToast('Insufficient Cash!', true);
            return;
        }
    }

    const payload = {
        items: cart.map(i => ({ product_id: i.id, quantity: i.qty })),
        payment_method: method
    };

    try {
        const res = await fetch('/pos/api/order', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await res.json();

        if (res.ok) {
            showToast('Transaction Successful!');
            closePaymentModal();
            cart = [];
            renderCart();
            // Reload page to update stock displayed
            setTimeout(() => window.location.reload(), 1500);
        } else {
            showToast(data.error || 'Transaction Failed', true);
        }
    } catch (err) {
        showToast('Network Error', true);
    }
}
