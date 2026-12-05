const deliveryLabels = {
    pending: "Pending dispatch",
    out_for_delivery: "Out for delivery",
    completed: "Delivered",
};

const readyOrderActions = {
    placed: ["Confirm order", "confirmed"],
    confirmed: ["Start preparing", "preparing"],
    preparing: ["Mark ready", "ready"],
};

function deliveryPath(orderId) {
    return `/orders/${orderId}/delivery`;
}

async function showDeliveryProgress(orderId) {
    const output = element("delivery-tracking-result");
    output.textContent = "";
    const delivery = await api(deliveryPath(orderId));
    if (delivery) {
        output.textContent = `Order #${orderId} · ${deliveryLabels[delivery.status]}`;
        return;
    }
    const order = await api(`/orders/${orderId}`);
    const label = order.status === "cancelled" ? "Cancelled" : "Waiting for a delivery to be created";
    output.textContent = `Order #${orderId} · ${label}`;
}

async function changeManagedOrder(path, method, values = null) {
    const selector = element("managed-order-restaurant");
    selector.disabled = true;
    try {
        await api(path, method, values);
        await loadManagedOrders();
    } finally {
        selector.disabled = false;
    }
}

function driverAssignmentForm(orderId, driverName) {
    const form = textNode("form", "", "order-driver-form");
    const label = textNode("label", "Driver name");
    const input = document.createElement("input");
    input.name = "driver_name";
    input.required = true;
    input.maxLength = 100;
    input.value = driverName || "";
    label.append(input);
    form.append(label, textNode("button", "Save driver"));
    form.addEventListener("submit", function (event) {
        event.preventDefault();
        run(function () {
            return changeManagedOrder(deliveryPath(orderId), "PATCH", { driver_name: input.value });
        });
    });
    return form;
}

function showDeliveryActions(output, order) {
    const orderId = order.order_id;
    const readyAction = readyOrderActions[order.status];
    if (readyAction) {
        const [label, nextStatus] = readyAction;
        output.append(actionButton(label, function () {
            return changeManagedOrder(`/orders/${orderId}/status`, "PATCH", { status: nextStatus });
        }));
    } else if (!order.delivery_status && order.status === "ready") {
        output.append(actionButton("Create delivery", function () {
            return changeManagedOrder(deliveryPath(orderId), "POST");
        }));
    } else if (order.delivery_status === "pending" && order.status === "ready") {
        output.append(driverAssignmentForm(orderId, order.driver_name));
        if (order.driver_name) {
            output.append(actionButton("Dispatch", function () {
                return changeManagedOrder(deliveryPath(orderId), "PATCH", { status: "out_for_delivery" });
            }));
        }
    } else if (order.delivery_status === "out_for_delivery" && order.status === "out_for_delivery") {
        output.append(actionButton("Complete delivery", function () {
            return changeManagedOrder(deliveryPath(orderId), "PATCH", { status: "completed" });
        }));
    }
}

function managedOrderRow(order) {
    const heading = textNode("th", `#${order.order_id}`);
    heading.scope = "row";
    const delivery = textNode("td", deliveryLabels[order.delivery_status] || "No delivery created");
    if (order.driver_name) delivery.append(textNode("p", order.driver_name, "muted"));
    const actions = document.createElement("td");
    showDeliveryActions(actions, order);
    const row = document.createElement("tr");
    row.append(heading, textNode("td", order.status.replaceAll("_", " ")), delivery, actions);
    return row;
}

async function loadManagedOrders() {
    const selector = element("managed-order-restaurant");
    const rows = element("managed-order-rows");
    const table = element("managed-orders-table");
    const message = element("managed-orders-message");
    rows.replaceChildren();
    table.hidden = true;
    message.hidden = true;
    if (!selector.value) {
        message.textContent = "No restaurants to manage.";
        message.hidden = false;
        return;
    }

    selector.disabled = true;
    try {
        const orders = await api(`/restaurants/${selector.value}/orders`);
        rows.replaceChildren(...orders.map(managedOrderRow));
        table.hidden = orders.length === 0;
        message.textContent = "No orders for this restaurant yet.";
        message.hidden = orders.length > 0;
    } finally {
        selector.disabled = false;
    }
}

async function showManagedOrders() {
    const section = element("delivery-management");
    section.hidden = !canManageRestaurants();
    if (section.hidden) return;

    const selector = element("managed-order-restaurant");
    const previous = selector.value;
    const options = restaurants.filter(function (restaurant) {
        return canEditRestaurant(restaurant.id);
    }).map(function (restaurant) {
        return new Option(restaurant.name, restaurant.id);
    });
    selector.replaceChildren(...options);
    if (options.some(function (option) { return option.value === previous; })) {
        selector.value = previous;
    }
    element("managed-order-controls").hidden = options.length === 0;
    await loadManagedOrders();
}

element("managed-order-restaurant").addEventListener("change", function () {
    run(loadManagedOrders);
});

const deliveryTrackingForm = element("delivery-tracking-form");
deliveryTrackingForm.addEventListener("submit", function (event) {
    event.preventDefault();
    run(function () { return showDeliveryProgress(deliveryTrackingForm.elements.order_id.valueAsNumber); });
});

const deliveryTrackingView = element("order-history-view");
const deliveryViewObserver = new MutationObserver(function () {
    if (!deliveryTrackingView.hidden) return;
    deliveryTrackingForm.reset();
    element("delivery-tracking-result").textContent = "";
});
deliveryViewObserver.observe(deliveryTrackingView, { attributes: true, attributeFilter: ["hidden"] });
